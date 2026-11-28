"""RCAEval dataset adapter with strict oracle/feature separation and incident-level splitting."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class IncidentRecord:
    """Telemetry-only view of an incident. Contains NO ground-truth labels or oracle timestamps."""

    case_id: str
    system_id: str
    telemetry: pd.DataFrame  # Must contain 'event_time' (float/int epoch seconds) + metric columns
    candidate_services: tuple[str, ...]
    has_arrival_time: bool = False


@dataclass(frozen=True)
class IncidentOracle:
    """Isolated ground-truth oracle metadata. Never passed to feature extractors or baselines."""

    case_id: str
    system_id: str
    fault_family: str
    root_cause_service: str
    fault_injection_time: float


@dataclass(frozen=True)
class IncidentBundle:
    """Paired record + oracle for evaluation harness only."""

    record: IncidentRecord
    oracle: IncidentOracle


def anonymize_case_id(raw_name: str, system_id: str) -> str:
    digest = hashlib.sha256(f"{system_id}:{raw_name}".encode("utf-8")).hexdigest()[:12]
    return f"{system_id}_{digest}"


def extract_service_from_metric_col(col: str) -> str | None:
    """Extract service name from RCAEval metric column (e.g. 'adservice_cpu' -> 'adservice')."""
    low = col.lower()
    if low in ("time", "event_time", "timestamp") or low.startswith(("time.", "unnamed:")):
        return None
    if "_" in col:
        return col.split("_", 1)[0]
    return col


def infer_system_id(suite_name: str) -> str:
    s = suite_name.lower()
    if "ob" in s:
        return "online_boutique"
    if "ss" in s:
        return "sock_shop"
    if "tt" in s:
        return "train_ticket"
    return suite_name


def load_rcaeval_suite(
    suite_dir: Path,
    suite_name: str,
    max_cases: int | None = None,
) -> tuple[list[IncidentBundle], list[dict[str, str]]]:
    """Load extracted RCAEval suite into isolated (IncidentRecord, IncidentOracle) bundles.

    Logs any failed/malformed cases explicitly rather than dropping silently.
    """
    bundles: list[IncidentBundle] = []
    failed_cases: list[dict[str, str]] = []
    system_id = infer_system_id(suite_name)

    if not suite_dir.exists():
        raise FileNotFoundError(f"Suite directory not found: {suite_dir}")

    # Find directories containing data.csv (or simple_data.csv) and inject_time.txt
    data_files = sorted(suite_dir.rglob("data.csv"))
    if not data_files:
        data_files = sorted(suite_dir.rglob("simple_data.csv"))

    for csv_path in data_files:
        if max_cases is not None and len(bundles) >= max_cases:
            break
        case_dir = csv_path.parent
        inject_file = case_dir / "inject_time.txt"

        try:
            if not inject_file.exists():
                raise ValueError("Missing inject_time.txt")
            inject_time = float(inject_file.read_text(encoding="utf-8").strip().splitlines()[0])

            # RCAEval structure can be either:
            #   A) {suite}/{service}_{fault}/{run_id}/data.csv  (3-level, run_id is numeric)
            #   B) {suite}/{re1ob_service_fault_runid}/data.csv (2-level, case_dir name encodes all)
            # Detect by checking if case_dir.name is numeric (run_id = level A)
            if case_dir.name.isdigit():
                # Level A: parent dir encodes service+fault
                fault_dir_name = case_dir.parent.name
                raw_case_name = f"{fault_dir_name}_{case_dir.name}"
            else:
                fault_dir_name = case_dir.name
                raw_case_name = fault_dir_name

            # Parse service and fault_family from fault_dir_name
            parts = fault_dir_name.split("_")
            if parts[0].startswith(("re1", "re2", "re3")) and len(parts) >= 4:
                root_service, fault_family = parts[1], parts[2]
            elif len(parts) >= 2:
                root_service, fault_family = parts[0], parts[1]
            else:
                raise ValueError(f"Cannot parse root_service/fault_family from '{fault_dir_name}'")

            df = pd.read_csv(csv_path)
            if "time" not in df.columns:
                raise ValueError("Missing 'time' column in telemetry CSV")
            drop_cols = [c for c in df.columns if c.lower().startswith(("time.", "unnamed:"))]
            if drop_cols:
                df = df.drop(columns=drop_cols)
            df = df.rename(columns={"time": "event_time"}).sort_values("event_time").reset_index(drop=True)

            # Candidate services derived strictly from telemetry column names, never from directory name
            services = sorted({s for c in df.columns if (s := extract_service_from_metric_col(c)) is not None})
            if not services:
                raise ValueError("No service metric columns found")

            case_id = anonymize_case_id(raw_case_name, system_id)
            record = IncidentRecord(
                case_id=case_id,
                system_id=system_id,
                telemetry=df,
                candidate_services=tuple(services),
                has_arrival_time=False,
            )
            oracle = IncidentOracle(
                case_id=case_id,
                system_id=system_id,
                fault_family=fault_family,
                root_cause_service=root_service,
                fault_injection_time=inject_time,
            )
            bundles.append(IncidentBundle(record=record, oracle=oracle))
        except Exception as exc:
            failed_cases.append({"case_dir": str(case_dir), "error": repr(exc)})

    return bundles, failed_cases


def split_incidents_stratified(
    bundles: Iterable[IncidentBundle],
    train_ratio: float = 0.5,
    val_ratio: float = 0.25,
    seed: int = 42,
) -> dict[str, list[IncidentBundle]]:
    """Deterministic incident-level stratified split by (system_id, fault_family)."""
    rng = np.random.default_rng(seed)
    groups: dict[tuple[str, str], list[IncidentBundle]] = {}
    for b in bundles:
        key = (b.oracle.system_id, b.oracle.fault_family)
        groups.setdefault(key, []).append(b)

    splits: dict[str, list[IncidentBundle]] = {"train": [], "val": [], "test": []}
    for key in sorted(groups.keys()):
        items = list(groups[key])
        idx = rng.permutation(len(items))
        n_train = max(1, int(round(len(items) * train_ratio))) if len(items) >= 3 else max(1, len(items) - 1)
        n_val = max(1, int(round(len(items) * val_ratio))) if len(items) - n_train >= 2 else max(0, len(items) - n_train - 1)
        for pos, i in enumerate(idx):
            if pos < n_train:
                splits["train"].append(items[i])
            elif pos < n_train + n_val:
                splits["val"].append(items[i])
            else:
                splits["test"].append(items[i])
    return splits
