"""Reproduce RCA-05 dataset, split and test evidence from the local pinned RE1 files."""

from __future__ import annotations

import argparse
import csv
import json
import platform
import subprocess
import sys
from collections import Counter
from dataclasses import asdict, replace
from importlib.metadata import version
from itertools import combinations
from pathlib import Path
from time import perf_counter

import numpy as np

from src.baselines.ranking import NSigmaBaseline, RankingResult, RobustMADBaseline
from src.data.rcaeval_adapter import (
    RCAEVAL_DATASET_VERSION,
    IncidentBundle,
    extract_service_from_metric_col,
    load_rcaeval_suite,
    scenario_key,
    split_incidents_grouped,
    split_incidents_stratified,
    split_leave_one_system_out,
)
from src.data.rcaeval_inventory import validate_extracted_inventory
from src.replay.causal_gate import CausalTelemetryGate

ROOT = Path(__file__).resolve().parents[2]
AUDITS = ROOT / "artifacts" / "audits"
INPUT_MANIFEST = ROOT / "artifacts" / "manifests" / "rcaeval_sample_download.json"
RAW = ROOT / "data" / "raw" / "rcaeval"
SUITES = ("RE1-OB", "RE1-SS")
SEED = 42
SPLIT_NAMES = ("train", "val", "test")
INFRASTRUCTURE = {"PassthroughCluster", "InboundPassthroughClusterIpv4", "istio-init"}
SCHEMA_EXAMPLES = {
    "RE1-OB": {"adservice_cpu": "adservice", "frontend-external_load": "frontend-external",
               "PassthroughCluster_load": None, "time": None},
    "RE1-SS": {"carts_container-cpu-system-seconds-total": "carts",
               "carts-db_container-memory-rss": "carts-db",
               "front-end_istio-latency-90": "front-end",
               "192-168-37-154-9100_node-network-receive-drop-total": None},
}


def _write_json(path: Path, payload: dict) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as output:
        output.write(json.dumps(payload, indent=2, allow_nan=False) + "\n")


def _ids(splits: dict[str, list[IncidentBundle]]) -> dict[str, list[str]]:
    return {name: [b.record.case_id for b in items] for name, items in splits.items()}


def _split_manifest(splits: dict, reverse_splits: dict, cohort: list[IncidentBundle]) -> dict:
    ids = _ids(splits)
    scenarios = {name: {scenario_key(b) for b in items} for name, items in splits.items()}
    cohort_scenarios = {scenario_key(b) for b in cohort}
    overlaps = {}
    for left, right in combinations(SPLIT_NAMES, 2):
        shared_cases = sorted(set(ids[left]) & set(ids[right]))
        shared_scenarios = sorted(scenarios[left] & scenarios[right])
        overlaps[f"{left}__{right}"] = {
            "incident_count": len(shared_cases), "incident_ids": shared_cases,
            "scenario_count": len(shared_scenarios), "scenario_keys": shared_scenarios,
        }
    return {
        "seed": SEED,
        "order_independent": ids == _ids(reverse_splits),
        "complete_incident_partition": Counter(b.record.case_id for b in cohort) == Counter(
            case_id for case_ids in ids.values() for case_id in case_ids
        ),
        "pairwise_overlaps": overlaps,
        "splits": {
            name: {
                "incident_count": len(items),
                "scenario_count": len(scenarios[name]),
                "effective_incident_ratio": len(items) / len(cohort),
                "fraction_of_cohort_scenarios": len(scenarios[name]) / len(cohort_scenarios),
                "system_distribution": dict(sorted(Counter(b.record.system_id for b in items).items())),
                "fault_family_distribution": dict(sorted(Counter(b.oracle.fault_family for b in items).items())),
                "case_ids": ids[name],
                "scenario_keys": sorted(scenarios[name]),
            }
            for name, items in splits.items()
        },
    }


def _inspect_case(bundle: IncidentBundle, suite: str) -> dict:
    record, oracle, audit = bundle.record, bundle.oracle, bundle.load_audit
    telemetry = record.telemetry
    times = telemetry["event_time"]
    with (RAW / suite / audit.telemetry_path).open(encoding="utf-8", newline="") as source:
        columns = next(csv.reader(source))

    # Pinned RE1 headers use a single separator in each metric column. Compare all
    # actual mappings to that release-specific reference and explicit infrastructure rules.
    expected = {}
    for col in columns:
        entity, separator, metric = col.partition("_")
        expected[col] = (
            entity if separator and not metric.startswith("node-") and entity not in INFRASTRUCTURE
            else None
        )
    actual = {col: extract_service_from_metric_col(col) for col in columns}
    return {
        "case_id": record.case_id,
        **asdict(audit),
        "system_id": record.system_id,
        "fault_family": oracle.fault_family,
        "root_cause_service": oracle.root_cause_service,
        "retained_rows": len(times),
        "finite_and_sorted": bool(np.isfinite(times).all() and times.is_monotonic_increasing),
        "first_event_time": float(times.iloc[0]),
        "last_event_time": float(times.iloc[-1]),
        "injection_time": oracle.fault_injection_time,
        "injection_inside_coverage": bool(times.iloc[0] <= oracle.fault_injection_time <= times.iloc[-1]),
        "root_candidate_present": oracle.root_cause_service in record.candidate_services,
        "candidate_services": record.candidate_services,
        "candidate_set_matches_header": set(record.candidate_services) == {s for s in expected.values() if s},
        "mapped_service_column_count": sum(service is not None for service in actual.values()),
        "mapping_mismatches": {
            col: {"expected": expected[col], "actual": service}
            for col, service in actual.items() if service != expected[col]
        },
    }


def _rank_signature(result: RankingResult) -> tuple:
    return result.ranked_services, result.service_scores, result.top_score, result.margin, result.records_processed


def _real_prefix_check(bundle: IncidentBundle) -> dict:
    record, telemetry = bundle.record, bundle.record.telemetry
    delay = 3.0
    gate = CausalTelemetryGate(simulated_ingestion_delay=delay)
    anchor = float(telemetry["event_time"].iloc[60])
    decision = anchor + 30 + delay
    available = telemetry["event_time"] + delay <= decision
    prefix = gate.slice_prefix(record, decision)

    mutated = telemetry.copy()
    mutated.loc[~available, telemetry.columns.drop("event_time")] = 1e9
    mutated_prefix = gate.slice_prefix(replace(record, telemetry=mutated), decision)
    truncated_prefix = gate.slice_prefix(replace(record, telemetry=telemetry.loc[available]), decision)
    results = {}
    for baseline in (NSigmaBaseline(), RobustMADBaseline()):
        reference = baseline.rank(prefix, record.candidate_services, anchor)
        changed = baseline.rank(mutated_prefix, record.candidate_services, anchor)
        truncated = baseline.rank(truncated_prefix, record.candidate_services, anchor)
        results[baseline.name] = {
            "top_service": reference.ranked_services[0],
            "top_score": reference.top_score,
            "margin": reference.margin,
            "records_processed": reference.records_processed,
            "all_candidates_ranked": set(reference.ranked_services) == set(record.candidate_services),
            "same_after_future_mutation": _rank_signature(reference) == _rank_signature(changed),
            "same_after_future_truncation": _rank_signature(reference) == _rank_signature(truncated),
        }
    return {
        "case_id": record.case_id,
        "historical_case_id": bundle.load_audit.historical_case_id,
        "system_id": record.system_id,
        "removed_timestamp_rows": bundle.load_audit.removed_timestamp_rows,
        "decision_time": decision,
        "anchor_time": anchor,
        "simulated_delay_seconds": delay,
        "future_rows": int((~available).sum()),
        "prefix_matches_availability_rule": prefix.equals(telemetry.loc[available]),
        "baselines": results,
    }


def _record_execution(command: list[str]) -> dict:
    start = perf_counter()
    proc = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return {
        "command": command, "exit_code": proc.returncode, "elapsed_seconds": round(perf_counter() - start, 3),
        "stdout": proc.stdout, "stderr": proc.stderr,
    }


def _ranking_negative_control() -> dict:
    code = """
from unittest.mock import patch
import pytest

with patch("src.baselines.ranking.extract_service_from_metric_col",
           lambda col: col.split("_", 1)[0]):
    raise SystemExit(pytest.main(["-q", "-p", "no:cacheprovider", "tests/test_rca_05.py",
                                  "-k", "ranking_positive_control"]))
"""
    result = _record_execution([sys.executable, "-c", code])
    result["expected_exit_code"] = 1
    result["both_ranking_controls_failed_as_expected"] = result["exit_code"] == 1 and all(
        f"FAILED tests/test_rca_05.py::test_ranking_positive_control_and_causal_invariance[{baseline}]"
        in result["stdout"] for baseline in ("NSigmaBaseline", "RobustMADBaseline")
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path, help="New directory for evidence and manifests")
    args = parser.parse_args()
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=False)

    source_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    tracked_dirty = bool(subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, text=True
    ).strip())
    input_manifest = json.loads(INPUT_MANIFEST.read_text(encoding="utf-8"))
    bundles = []
    case_rows = []
    suites = {}
    real_checks = []
    for suite in SUITES:
        suite_dir = RAW / suite
        archive_name = f"{suite}.zip"
        pinned = input_manifest["files"][archive_name]
        info = suites[suite] = {"expected_incidents": 125}
        try:
            inventory = validate_extracted_inventory(
                suite_dir, RAW / archive_name,
                expected_size_bytes=pinned["size_bytes"], expected_md5=pinned["md5"],
            )
            info["inventory"] = inventory
            if not inventory["matches_pinned_archive"]:
                info["error"] = "Extraction does not match pinned archive"
                continue
            suite_bundles, failures = load_rcaeval_suite(suite_dir, suite)
        except (OSError, ValueError) as exc:
            info["error"] = repr(exc)
            continue
        suite_rows = [_inspect_case(bundle, suite) for bundle in suite_bundles]
        seen_headers = {col for b in suite_bundles for col in b.record.telemetry.columns}
        seen_headers.add("time")
        info.update(
            loaded_incidents=len(suite_bundles),
            failed_incidents=failures,
            input_rows=sum(row["input_rows"] for row in suite_rows),
            removed_timestamp_rows=sum(row["removed_timestamp_rows"] for row in suite_rows),
            affected_incidents=sum(row["removed_timestamp_rows"] > 0 for row in suite_rows),
            retained_rows=sum(row["retained_rows"] for row in suite_rows),
            candidate_services=sorted({service for row in suite_rows for service in row["candidate_services"]}),
            schema_examples={
                col: {"observed_in_headers": col in seen_headers,
                      "expected": expected, "actual": extract_service_from_metric_col(col)}
                for col, expected in SCHEMA_EXAMPLES[suite].items()
            },
        )
        bundles.extend(suite_bundles)
        case_rows.extend(suite_rows)
        # The first ordinary case and first affected case in source path order from each suite.
        for affected in (False, True):
            candidates = sorted(
                (b for b in suite_bundles if bool(b.load_audit.removed_timestamp_rows) == affected),
                key=lambda b: b.load_audit.telemetry_path,
            )
            if candidates:
                real_checks.append(_real_prefix_check(candidates[0]))

    audit_2b = json.loads((AUDITS / "RCA-01.2B_evidence.json").read_text(encoding="utf-8"))
    historical_removed = {
        row["case_id"]: row["nan_timestamp_rows"] for row in audit_2b["task3_nonfinite_timestamp_incidents"]
    }
    with (AUDITS / "RCA-01.2_alert_diagnostics.csv").open(encoding="utf-8", newline="") as source:
        historical_labels = {
            row["case_id"]: (row["system_id"], row["root_cause_service"], row["fault_family"])
            for row in csv.DictReader(source)
        }
    removed = {
        row["historical_case_id"]: row["removed_timestamp_rows"]
        for row in case_rows if row["removed_timestamp_rows"]
    }
    scenario_sizes = Counter(scenario_key(b) for b in bundles)
    checks = {
        "complete_verified_extractions": all(
            info.get("inventory", {}).get("matches_pinned_archive") and "error" not in info
            for info in suites.values()
        ),
        "all_250_loaded_without_failures": len(bundles) == 250 and all(
            info.get("loaded_incidents") == info["expected_incidents"] and not info["failed_incidents"]
            for info in suites.values()
        ),
        "all_250_case_ids_unique_and_historically_linked": (
            len({row["case_id"] for row in case_rows}) == len({row["historical_case_id"] for row in case_rows}) == 250
            and {row["historical_case_id"]: scenario_key(b) for row, b in zip(case_rows, bundles)} == historical_labels
        ),
        "exactly_472_rows_removed_in_five_historical_cases": len(removed) == 5
        and sum(removed.values()) == 472 and removed == historical_removed,
        "finite_ordered_coverage_and_injection_membership": len(case_rows) == 250 and all(
            row["finite_and_sorted"] and row["injection_inside_coverage"]
            and row["first_event_time"] < row["injection_time"] < row["last_event_time"]
            and row["injection_timestamp_present"] and row["duplicate_finite_timestamps"] == 0
            and row["retained_rows"] + row["removed_timestamp_rows"] == row["input_rows"]
            for row in case_rows
        ),
        "RE1_candidate_mapping_and_membership": len(case_rows) == 250 and all(
            row["root_candidate_present"] and row["candidate_set_matches_header"]
            and not row["mapping_mismatches"] for row in case_rows
        ) and all(
            row["observed_in_headers"] and row["expected"] == row["actual"]
            for info in suites.values() for row in info.get("schema_examples", {}).values()
        ),
        "real_prefix_rankings_invariant_in_both_systems": len(real_checks) == 4 and all(
            check["future_rows"] > 0 and check["prefix_matches_availability_rule"] and all(
                result["top_score"] > 0 and result["all_candidates_ranked"]
                and result["same_after_future_mutation"] and result["same_after_future_truncation"]
                for result in check["baselines"].values()
            ) for check in real_checks
        ),
    }

    dataset = {"name": "RCAEval", "version": RCAEVAL_DATASET_VERSION, "suites": SUITES, "status": "exploratory"}
    artifacts = {}
    if checks["all_250_loaded_without_failures"] and checks["all_250_case_ids_unique_and_historically_linked"]:
        ordered = sorted(bundles, key=lambda b: b.record.case_id)
        incident = split_incidents_stratified(ordered, seed=SEED)
        grouped = split_incidents_grouped(ordered, seed=SEED)
        incident_manifest = _split_manifest(
            incident, split_incidents_stratified(reversed(ordered), seed=SEED), ordered,
        )
        grouped_manifest = _split_manifest(
            grouped, split_incidents_grouped(reversed(ordered), seed=SEED), ordered,
        )
        loso = {}
        for system in sorted({b.record.system_id for b in ordered}):
            fold = split_leave_one_system_out(ordered, system, seed=SEED)
            manifest = _split_manifest(
                fold, split_leave_one_system_out(reversed(ordered), system, seed=SEED), ordered,
            )
            manifest["held_out_system_exclusive"] = (
                {b.record.system_id for b in fold["test"]} == {system}
                and all(b.record.system_id != system for b in fold["train"] + fold["val"])
            )
            loso[system] = manifest

        checks["all_splits_complete_deterministic_and_incident_disjoint"] = all(
            m["complete_incident_partition"] and m["order_independent"]
            and all(overlap["incident_count"] == 0 for overlap in m["pairwise_overlaps"].values())
            for m in (incident_manifest, grouped_manifest, *loso.values())
        )
        checks["grouped_150_50_50_incidents_and_30_10_10_scenarios"] = (
            Counter(scenario_sizes.values()) == {5: 50}
            and [grouped_manifest["splits"][name]["incident_count"] for name in SPLIT_NAMES] == [150, 50, 50]
            and [grouped_manifest["splits"][name]["scenario_count"] for name in SPLIT_NAMES] == [30, 10, 10]
            and all(overlap["scenario_count"] == 0 for overlap in grouped_manifest["pairwise_overlaps"].values())
        )
        checks["both_LOSO_folds_system_exclusive_and_scenario_disjoint"] = len(loso) == 2 and all(
            m["held_out_system_exclusive"]
            and all(overlap["scenario_count"] == 0 for overlap in m["pairwise_overlaps"].values())
            for m in loso.values()
        )
        shared = {"schema_version": 1, "dataset": dataset, "seed": SEED}
        artifacts = {
            "RCA-05_RE1_incident_split_v1.json": {
                **shared, "regime": "incident", "interpretation": "within-scenario repeatability",
                "requested_ratios": {"train": 0.5, "val": 0.25, "test": 0.25}, **incident_manifest,
            },
            "RCA-05_RE1_grouped_split_v1.json": {
                **shared, "regime": "scenario_grouped", "interpretation": "unseen-scenario generalization",
                "requested_scenario_ratios": {"train": 0.6, "val": 0.2, "test": 0.2}, **grouped_manifest,
            },
            "RCA-05_RE1_loso_split_v1.json": {
                **shared, "regime": "leave_one_system_out", "interpretation": "held-out system generalization",
                "development_validation_scenario_ratio": 0.2, "folds_by_held_out_system": loso,
            },
            "RCA-05_case_id_mapping_v1.json": {
                **shared, "case_id_scheme": "rcaeval-case-v1",
                "cases": [
                    {"suite_name": row["suite_name"], "historical_case_id": row["historical_case_id"],
                     "case_id": row["case_id"]}
                    for row in sorted(case_rows, key=lambda row: row["historical_case_id"])
                ],
            },
        }
    for filename, payload in artifacts.items():
        _write_json(out / filename, payload)

    pytest = [sys.executable, "-m", "pytest", "-q"]
    test_runs = {
        "targeted": _record_execution([*pytest, "tests/test_rca_05.py"]),
        "complete": _record_execution(pytest),
    }
    checks["targeted_and_complete_test_suites"] = all(run["exit_code"] == 0 for run in test_runs.values())
    negative_control = _ranking_negative_control()
    checks["old_parser_fails_both_ranking_controls"] = negative_control["both_ranking_controls_failed_as_expected"]
    evidence = {
        "audit_id": "RCA-05", "schema_version": 1, "scientific_validation": "HOLD", "dataset": dataset,
        "runtime": {"interpreter": sys.executable, "python": platform.python_version(), "platform": platform.platform(),
                    "dependencies": {name: version(name) for name in ("numpy", "pandas", "pytest", "scipy", "scikit-learn")},
                    "git_head": source_commit, "tracked_changes_present": tracked_dirty},
        "checks": checks, "technical_acceptance_met": all(checks.values()),
        "suites": suites, "scenario_size_distribution": dict(sorted(Counter(scenario_sizes.values()).items())),
        "removed_rows_by_affected_historical_case_id": removed,
        "cases": sorted(case_rows, key=lambda row: row["case_id"]),
        "representative_real_prefix_checks": real_checks,
        "tests": {**test_runs, "historical_mapper_negative_control": negative_control},
        "companion_artifacts": sorted(artifacts),
    }
    _write_json(out / "RCA-05_evidence.json", evidence)
    print(json.dumps(checks, indent=2, allow_nan=False))
    for label, run in test_runs.items():
        print(f"{label} pytest (exit {run['exit_code']})")
        print(run["stdout"], end="")
        if run["stderr"]:
            print(run["stderr"], end="", file=sys.stderr)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
