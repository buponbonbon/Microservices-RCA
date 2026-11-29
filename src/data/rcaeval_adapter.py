"""RCAEval incident loading with separate telemetry, oracle and audit metadata."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

RCAEVAL_DATASET_VERSION = "zenodo-14590730"

_METRIC_SUFFIX = re.compile(
    r"(?:cpu|mem|workload|load|error|latency(?:-[0-9]+)?|(?:container|istio|node)(?:-[a-z0-9]+)+)"
)
_NON_SERVICE_ENTITIES = {"InboundPassthroughClusterIpv4", "PassthroughCluster", "istio-init"}
_SYSTEMS = {"ob": "online_boutique", "ss": "sock_shop", "tt": "train_ticket"}


@dataclass(frozen=True)
class IncidentRecord:
    """Telemetry-only view of an incident. Contains no oracle fields."""

    case_id: str
    system_id: str
    telemetry: pd.DataFrame
    candidate_services: tuple[str, ...]
    has_arrival_time: bool = False


@dataclass(frozen=True)
class IncidentOracle:
    """Ground-truth metadata for offline evaluation."""

    case_id: str
    system_id: str
    fault_family: str
    root_cause_service: str
    fault_injection_time: float


@dataclass(frozen=True)
class IncidentLoadAudit:
    """Source identity and cleaning diagnostics for the evaluation harness."""

    suite_name: str
    dataset_version: str
    telemetry_path: str
    historical_case_id: str
    input_rows: int
    removed_timestamp_rows: int
    finite_timestamps_ordered_on_input: bool
    duplicate_finite_timestamps: int
    injection_timestamp_present: bool
    invalid_metric_values: int
    ignored_columns: tuple[str, ...]


@dataclass(frozen=True)
class IncidentBundle:
    """Paired record and oracle for the evaluation harness."""

    record: IncidentRecord
    oracle: IncidentOracle
    load_audit: IncidentLoadAudit | None = None


class DuplicateCaseIDError(ValueError):
    """The same canonical incident ID was observed more than once."""


def historical_case_id(raw_name: str, system_id: str) -> str:
    digest = hashlib.sha256(f"{system_id}:{raw_name}".encode("utf-8")).hexdigest()[:12]
    return f"{system_id}_{digest}"


def anonymize_case_id(
    raw_name: str, system_id: str, suite_name: str, dataset_version: str = RCAEVAL_DATASET_VERSION,
) -> str:
    """Hash the versioned dataset identity and case name without exposing the source label."""
    if not suite_name.strip() or not dataset_version.strip():
        raise ValueError("suite_name and dataset_version must be nonempty")
    identity = json.dumps([
        "rcaeval-case-v1", suite_name.strip().casefold(), dataset_version.strip(), system_id, raw_name,
    ])
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:32]
    return f"{system_id}_{digest}"


def _metric_parts(col: str) -> tuple[str, str] | None:
    entity, _, metric = col.rpartition("_")
    if entity and _METRIC_SUFFIX.fullmatch(metric):
        return entity, metric
    return None


def extract_service_from_metric_col(col: str) -> str | None:
    """Map simple, container and Istio metric columns using the RE1 header schema."""
    parts = _metric_parts(col)
    if parts is not None:
        entity, metric = parts
        if not metric.startswith("node-") and entity not in _NON_SERVICE_ENTITIES:
            return entity
    return None


def infer_system_id(suite_name: str) -> str:
    match = re.fullmatch(r"re[0-9]+[-_]?(ob|ss|tt)", suite_name.strip().lower())
    if match:
        return _SYSTEMS[match[1]]
    return suite_name.strip()


def _case_names(case_dir: Path) -> tuple[str, str]:
    if case_dir.name.isdigit():
        scenario = case_dir.parent.name
        return f"{scenario}_{case_dir.name}", scenario
    return case_dir.name, case_dir.name


def _parse_oracle_labels(scenario: str) -> tuple[str, str]:
    # Flat suites encode suite and run around the service/fault pair.
    flat = re.fullmatch(r"re[0-9]+-?(?:ob|ss|tt)_(.+)_[0-9]+", scenario, re.IGNORECASE)
    service, _, fault = (flat[1] if flat else scenario).rpartition("_")
    if not service or not fault:
        raise ValueError(f"Cannot parse root service and fault family from {scenario!r}")
    return service, fault


def load_rcaeval_suite(
    suite_dir: Path,
    suite_name: str,
    max_cases: int | None = None,
    *,
    dataset_version: str = RCAEVAL_DATASET_VERSION,
) -> tuple[list[IncidentBundle], list[dict[str, str | int]]]:
    """Load a suite and return an explicit ledger of malformed or missing incidents."""
    if not suite_dir.is_dir():
        raise FileNotFoundError(f"Suite directory not found: {suite_dir}")
    if max_cases is not None and max_cases < 0:
        raise ValueError("max_cases must be nonnegative")
    system_id = infer_system_id(suite_name)
    case_dirs = sorted({
        path.parent
        for filename in ("data.csv", "simple_data.csv", "inject_time.txt")
        for path in suite_dir.rglob(filename)
        if path.is_file()
    })
    if not case_dirs:
        raise ValueError(f"No incident inputs found in {suite_dir}")

    # Check identity across the entire inventory, including malformed and unselected cases.
    cases: dict[str, tuple[Path, str, str]] = {}
    for case_dir in case_dirs:
        raw_name, scenario = _case_names(case_dir)
        case_id = anonymize_case_id(raw_name, system_id, suite_name, dataset_version)
        if case_id in cases:
            raise DuplicateCaseIDError(f"Duplicate case ID {case_id}: {cases[case_id][0]} and {case_dir}")
        cases[case_id] = (case_dir, raw_name, scenario)

    bundles: list[IncidentBundle] = []
    failed_cases: list[dict[str, str | int]] = []
    for case_id, (case_dir, raw_name, scenario) in cases.items():
        if max_cases is not None and len(bundles) >= max_cases:
            break
        csv_path = case_dir / "data.csv"
        if not csv_path.is_file():
            csv_path = case_dir / "simple_data.csv"
        old_id = historical_case_id(raw_name, system_id)
        failure: dict[str, str | int] = {
            "case_dir": str(case_dir), "case_id": case_id, "historical_case_id": old_id,
        }

        try:
            if not csv_path.is_file():
                raise ValueError("Missing data.csv or simple_data.csv")
            df = pd.read_csv(csv_path)
            if "time" not in df.columns:
                raise ValueError("Missing 'time' column in telemetry CSV")
            times = pd.to_numeric(df.pop("time"), errors="coerce")
            finite = np.isfinite(times)
            input_rows = len(df)
            removed_rows = input_rows - int(finite.sum())
            failure.update(input_rows=input_rows, removed_timestamp_rows=removed_rows)
            if not finite.any():
                raise ValueError("No finite event timestamps")

            times = times.loc[finite]
            ordered_on_input = bool(times.is_monotonic_increasing)
            duplicate_times = int(times.duplicated().sum())
            metric_columns = [col for col in df.columns if _metric_parts(col) is not None]
            ignored_columns = tuple(col for col in df.columns if col not in metric_columns)
            services = tuple(sorted({
                service for col in metric_columns
                if (service := extract_service_from_metric_col(col)) is not None
            }))
            if not services:
                raise ValueError("No service metric columns found")

            df = df.loc[finite, metric_columns]
            numeric = df.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
            invalid_metric_values = int((df.notna() & numeric.isna()).to_numpy().sum())
            numeric.insert(0, "event_time", times)
            telemetry = numeric.sort_values("event_time", kind="stable", ignore_index=True)

            # Oracle validation cannot add candidates or change telemetry features.
            inject_file = case_dir / "inject_time.txt"
            if not inject_file.is_file():
                raise ValueError("Missing inject_time.txt")
            inject_time = float(inject_file.read_text(encoding="utf-8").splitlines()[0].strip())
            if not np.isfinite(inject_time) or not times.min() <= inject_time <= times.max():
                raise ValueError("Injection time outside finite telemetry coverage")
            root_service, fault_family = _parse_oracle_labels(scenario)

            record = IncidentRecord(case_id, system_id, telemetry, services)
            oracle = IncidentOracle(case_id, system_id, fault_family, root_service, inject_time)
            audit = IncidentLoadAudit(
                suite_name, dataset_version, csv_path.relative_to(suite_dir).as_posix(), old_id,
                input_rows, removed_rows, ordered_on_input, duplicate_times,
                bool(times.eq(inject_time).any()), invalid_metric_values, ignored_columns,
            )
            bundles.append(IncidentBundle(record, oracle, audit))
        except (OSError, ValueError, IndexError) as exc:
            failed_cases.append({**failure, "error": repr(exc)})

    return bundles, failed_cases


def scenario_key(bundle: IncidentBundle) -> tuple[str, str, str]:
    oracle = bundle.oracle
    return oracle.system_id, oracle.root_cause_service, oracle.fault_family


def _canonical_bundles(bundles: Iterable[IncidentBundle]) -> list[IncidentBundle]:
    ordered = sorted(bundles, key=lambda bundle: bundle.record.case_id)
    seen: set[str] = set()
    for bundle in ordered:
        case_id = bundle.record.case_id
        if case_id in seen:
            raise DuplicateCaseIDError(f"Duplicate case ID {case_id}")
        if case_id != bundle.oracle.case_id or bundle.record.system_id != bundle.oracle.system_id:
            raise ValueError(f"Record and oracle identities do not agree for {case_id}")
        seen.add(case_id)
    return ordered


def _allocate_split_counts(size: int, ratios: dict[str, float]) -> dict[str, int]:
    counts = dict.fromkeys(ratios, 0)
    active = [name for name, ratio in ratios.items() if ratio > 0]
    if size < len(active):
        # Small strata keep train first, then test when both are requested.
        priority = [name for name in ("train", "test", "val") if name in active]
        for name in priority[:size]:
            counts[name] = 1
        return counts
    remaining = size
    for index, name in enumerate(active[:-1]):
        reserved = len(active) - index - 1
        counts[name] = min(max(1, round(size * ratios[name])), remaining - reserved)
        remaining -= counts[name]
    counts[active[-1]] = remaining
    return counts


def _split(
    bundles: list[IncidentBundle], train_ratio: float, val_ratio: float, seed: int, *,
    grouped: bool, stratified: bool = True,
) -> dict[str, list[IncidentBundle]]:
    if not (0 <= train_ratio <= 1 and 0 <= val_ratio <= 1 and train_ratio + val_ratio <= 1):
        raise ValueError("Split ratios must be finite, nonnegative and sum to at most one")
    ratios = {"train": train_ratio, "val": val_ratio, "test": 1 - (train_ratio + val_ratio)}
    strata: dict[tuple[str, ...], dict[tuple[str, ...], list[IncidentBundle]]] = {}
    for bundle in bundles:
        scenario = scenario_key(bundle)
        system, _, fault = scenario
        stratum = (system, fault) if stratified else ()
        unit = scenario if grouped else (bundle.record.case_id,)
        strata.setdefault(stratum, {}).setdefault(unit, []).append(bundle)

    rng = np.random.default_rng(seed)
    splits: dict[str, list[IncidentBundle]] = {name: [] for name in ratios}
    for _, stratum in sorted(strata.items()):
        units = [stratum[key] for key in sorted(stratum)]
        counts = _allocate_split_counts(len(units), ratios)
        order = rng.permutation(len(units))
        offset = 0
        for name, count in counts.items():
            for i in order[offset:offset + count]:
                splits[name].extend(units[i])
            offset += count

    for items in splits.values():
        items.sort(key=lambda bundle: bundle.record.case_id)
    return splits


def split_incidents_stratified(
    bundles: Iterable[IncidentBundle], train_ratio: float = 0.5, val_ratio: float = 0.25,
    seed: int = 42,
) -> dict[str, list[IncidentBundle]]:
    """Stratify incidents by system and fault family for within-scenario repeatability."""
    return _split(_canonical_bundles(bundles), train_ratio, val_ratio, seed, grouped=False)


def split_incidents_grouped(
    bundles: Iterable[IncidentBundle], train_ratio: float = 0.6, val_ratio: float = 0.2,
    seed: int = 42,
) -> dict[str, list[IncidentBundle]]:
    """Stratify whole scenarios by system and fault family for unseen-scenario evaluation.

    Ratios apply to scenario counts. Incident ratios can differ when group sizes vary.
    """
    return _split(_canonical_bundles(bundles), train_ratio, val_ratio, seed, grouped=True)


def split_leave_one_system_out(
    bundles: Iterable[IncidentBundle], held_out_system: str, val_ratio: float = 0.2,
    seed: int = 42,
) -> dict[str, list[IncidentBundle]]:
    """Hold out a full system and group the remaining scenarios for train and validation."""
    ordered = _canonical_bundles(bundles)
    test = [bundle for bundle in ordered if bundle.record.system_id == held_out_system]
    development = [bundle for bundle in ordered if bundle.record.system_id != held_out_system]
    if not test or not development:
        raise ValueError("LOSO requires the held-out system and at least one other system")
    if not 0 < val_ratio < 1:
        raise ValueError("LOSO validation ratio must be between zero and one")
    splits = _split(development, 1 - val_ratio, val_ratio, seed, grouped=True)
    if not splits["val"]:
        splits = _split(development, 1 - val_ratio, val_ratio, seed, grouped=True, stratified=False)
    if not splits["val"]:
        raise ValueError("Insufficient development scenarios for disjoint LOSO train and validation")
    splits["test"] = test
    return splits
