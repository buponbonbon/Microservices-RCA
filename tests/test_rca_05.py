"""RCA-05 regressions for telemetry integrity, candidate mapping, IDs and split units."""

from __future__ import annotations

import hashlib
from collections import Counter
from dataclasses import replace
from itertools import combinations
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from src.baselines.ranking import NSigmaBaseline, RobustMADBaseline
from src.data.rcaeval_adapter import (
    DuplicateCaseIDError,
    IncidentBundle,
    IncidentOracle,
    IncidentRecord,
    extract_service_from_metric_col,
    load_rcaeval_suite,
    scenario_key,
    split_incidents_grouped,
    split_incidents_stratified,
    split_leave_one_system_out,
)
from src.data.rcaeval_inventory import validate_extracted_inventory
from src.replay.causal_gate import CausalTelemetryGate


def _write_case(suite: Path, scenario: str, times: list, inject: str = "3") -> Path:
    case = suite / scenario / "1"
    case.mkdir(parents=True)
    pd.DataFrame({
        "time": times,
        "z_svc_cpu": ["bad"] + [2.0] * (len(times) - 1),
        "a_peer_container-memory-rss": [1.0] * len(times),
        "10-0-0-1_node-memory-active-bytes": [10.0] * len(times),
        "fault_injection_time": [9999] * len(times),
        "time.1": [9999] * len(times),
    }).to_csv(case / "data.csv", index=False)
    (case / "inject_time.txt").write_text(inject, encoding="utf-8")
    return case


def test_timestamp_cleaning_and_telemetry_only_candidates(tmp_path: Path) -> None:
    _write_case(tmp_path, "z_svc_cpu", [4.0, "broken", 2.0, np.inf, np.nan, 2.0, -np.inf, 3.0])
    _write_case(tmp_path, "hidden_label_mem", [2.0, 3.0, 4.0])
    bundles, failures = load_rcaeval_suite(tmp_path, "RE1-OB")
    assert not failures
    assert len(bundles) == 2
    labeled, found = bundles
    assert labeled.oracle.root_cause_service == "hidden_label"
    assert found.oracle.root_cause_service == "z_svc"
    assert found.oracle.fault_family == "cpu"
    for bundle in bundles:
        assert bundle.record.candidate_services == ("a_peer", "z_svc")
        assert set(bundle.record.telemetry.columns) == {
            "event_time", "z_svc_cpu", "a_peer_container-memory-rss", "10-0-0-1_node-memory-active-bytes",
        }
        assert not hasattr(bundle.record, "load_audit")
    assert found.record.telemetry["event_time"].tolist() == [2.0, 2.0, 3.0, 4.0]
    assert np.isnan(found.record.telemetry["z_svc_cpu"].iloc[-1])
    audit = found.load_audit
    assert audit.input_rows == 8
    assert audit.removed_timestamp_rows == 4
    assert not audit.finite_timestamps_ordered_on_input
    assert audit.duplicate_finite_timestamps == 1
    assert audit.injection_timestamp_present
    assert audit.invalid_metric_values == 1
    assert audit.ignored_columns == ("fault_injection_time", "time.1")


def test_malformed_incidents_are_accounted_for(tmp_path: Path) -> None:
    _write_case(tmp_path, "empty_cpu", [np.inf, np.nan], "2")
    _write_case(tmp_path, "outside_cpu", [1, 2], "3")
    _write_case(tmp_path, "unknown_cpu", [1, 2], "nan")
    missing_telemetry = _write_case(tmp_path, "missing_cpu", [1, 2], "1")
    (missing_telemetry / "data.csv").unlink()
    missing_inject = _write_case(tmp_path, "no_inject_cpu", [1, 2], "1")
    (missing_inject / "inject_time.txt").unlink()
    simple = _write_case(tmp_path, "z_svc_cpu", [1, 2], "1.5")
    (simple / "data.csv").rename(simple / "simple_data.csv")

    bundles, failures = load_rcaeval_suite(tmp_path, "RE1-SS")
    assert len(bundles) == 1
    assert bundles[0].load_audit.telemetry_path.endswith("/simple_data.csv")
    assert not bundles[0].load_audit.injection_timestamp_present
    assert len(failures) == 5
    assert failures[0]["removed_timestamp_rows"] == 2
    assert "No finite event timestamps" in failures[0]["error"]
    assert sum("Injection time outside" in failure["error"] for failure in failures) == 2
    assert any("Missing data.csv" in failure["error"] for failure in failures)
    assert any("Missing inject_time.txt" in failure["error"] for failure in failures)


def test_versioned_identity_and_duplicate_rejection(tmp_path: Path) -> None:
    _write_case(tmp_path, "z_svc_cpu", [2, 3, 4])
    original = load_rcaeval_suite(tmp_path, "RE1-OB")[0][0]
    other_suite = load_rcaeval_suite(tmp_path, "RE2-OB")[0][0]
    other_release = load_rcaeval_suite(tmp_path, "RE1-OB", dataset_version="other-release")[0][0]
    records = [original, other_suite, other_release]
    assert len({b.record.case_id for b in records}) == 3
    expected_legacy_digest = hashlib.sha256(b"online_boutique:z_svc_cpu_1").hexdigest()[:12]
    assert {b.load_audit.historical_case_id for b in records} == {
        f"online_boutique_{expected_legacy_digest}",
    }
    assert original.record.case_id == original.oracle.case_id
    assert len(original.record.case_id.rsplit("_", 1)[-1]) == 32
    assert "z_svc" not in original.record.case_id
    with pytest.raises(DuplicateCaseIDError, match=original.record.case_id):
        split_incidents_grouped([original, original])
    with pytest.raises(DuplicateCaseIDError, match=original.record.case_id):
        split_incidents_stratified([original, original])
    _write_case(tmp_path / "stale_extraction", "z_svc_cpu", [2, 3, 4])
    with pytest.raises(DuplicateCaseIDError, match=original.record.case_id):
        load_rcaeval_suite(tmp_path, "RE1-OB", max_cases=1)


def test_flat_layout_parses_underscore_service_labels(tmp_path: Path) -> None:
    case = _write_case(tmp_path, "nested_cpu", [2, 3, 4])
    case.rename(tmp_path / "re1ob_z_svc_cpu_1")
    bundles, failures = load_rcaeval_suite(tmp_path, "RE1-OB")
    assert not failures
    assert len(bundles) == 1
    assert scenario_key(bundles[0]) == ("online_boutique", "z_svc", "cpu")


def test_extracted_inventory_detects_missing_stale_and_changed_inputs(tmp_path: Path) -> None:
    archive_path = tmp_path / "fixture.zip"
    members = {"fixture/a/data.csv": "data", "fixture/a/inject_time.txt": "1", "fixture/b/data.csv": "more"}
    with ZipFile(archive_path, "w") as archive:
        for name, contents in members.items():
            archive.writestr(name, contents)
        extracted = tmp_path / "extracted"
        archive.extractall(extracted)
    metadata = {
        "expected_size_bytes": archive_path.stat().st_size,
        "expected_md5": hashlib.md5(archive_path.read_bytes(), usedforsecurity=False).hexdigest(),
    }
    result = validate_extracted_inventory(extracted, archive_path, **metadata)
    assert result["matches_pinned_archive"] and result["verified_file_count"] == 3
    (extracted / "fixture/a/inject_time.txt").unlink()
    (extracted / "fixture/b/data.csv").write_text("edit", encoding="utf-8")
    (extracted / "extra.txt").touch()
    result = validate_extracted_inventory(extracted, archive_path, **metadata)
    assert not result["matches_pinned_archive"]
    assert result["missing_files"] == ["fixture/a/inject_time.txt"]
    assert result["mismatched_files"] == ["fixture/b/data.csv"]
    assert result["extra_files"] == ["extra.txt"]
    with pytest.raises(ValueError, match="differs from pinned"):
        validate_extracted_inventory(extracted, archive_path, **{**metadata, "expected_md5": "0" * 32})


@pytest.mark.parametrize("baseline_class", [NSigmaBaseline, RobustMADBaseline])
def test_ranking_positive_control_and_causal_invariance(baseline_class) -> None:
    times = np.arange(40, dtype=float)
    signal = np.tile([-2.0, -1.0, 0.0, 1.0, 2.0], 8)
    anomaly_column = "z_svc_cpu"
    peer_column = "a_peer_istio-latency-90"
    df = pd.DataFrame({
        "event_time": times, anomaly_column: signal.copy(), peer_column: signal.copy(),
        "a_peer_run_id": "ignored", "svc_a_b_container-memory-rss": signal.copy(),
    })
    df.loc[df["event_time"] >= 20, anomaly_column] += 40
    assert {
        col: extract_service_from_metric_col(col) for col in df.columns
    } == {
        "event_time": None, anomaly_column: "z_svc", peer_column: "a_peer",
        "a_peer_run_id": None, "svc_a_b_container-memory-rss": "svc_a_b",
    }
    candidates = ("a_peer", "svc_a_b", "z_svc")
    record = IncidentRecord("synthetic", "synthetic", df, candidates)
    gate = CausalTelemetryGate(simulated_ingestion_delay=3.0)
    decision_time, anchor_time = 32.0, 20.0
    available = df["event_time"] + 3.0 <= decision_time

    def rank(data: pd.DataFrame):
        prefix = gate.slice_prefix(replace(record, telemetry=data), decision_time)
        return baseline_class().rank(prefix, candidates, anchor_time)

    reference = rank(df)
    assert set(reference.service_scores) == set(candidates)
    assert reference.records_processed == 30
    assert reference.ranked_services[0] == "z_svc"
    assert reference.service_scores["z_svc"] > reference.service_scores["a_peer"] > 0
    assert reference.margin > 0
    assert reference.top_score == reference.service_scores["z_svc"]

    future = df.copy()
    future.loc[~available, [anomaly_column, peer_column]] = 1e9
    for altered in (future, df.loc[available]):
        result = rank(altered)
        assert result.ranked_services == reference.ranked_services
        assert result.service_scores == reference.service_scores
        assert result.records_processed == reference.records_processed
        assert result.margin == reference.margin

    changed = df.copy()
    past_anomaly = available & (df["event_time"] >= anchor_time)
    changed.loc[past_anomaly, anomaly_column] -= 40
    changed.loc[past_anomaly, peer_column] += 40
    past_result = rank(changed)
    assert past_result.ranked_services[0] == "a_peer"
    assert past_result.service_scores["z_svc"] < reference.top_score
    assert past_result.service_scores["a_peer"] > reference.service_scores["a_peer"]
    assert past_result.margin > 0


@pytest.mark.parametrize("baseline_class", [NSigmaBaseline, RobustMADBaseline])
def test_incomplete_prefix_and_nonfinite_metric_values(baseline_class) -> None:
    prefix = pd.DataFrame({
        "event_time": [0, 1, 2, 3, 4, 5, 6, 7, 8],
        "svc_a_mem": [0, 1, 2, 3, 4, 50, np.inf, "invalid", -np.inf],
    })
    baseline = baseline_class()
    assert baseline.rank(prefix.iloc[:5], ("svc_a", "svc_b"), 5).top_score == 0
    assert baseline.rank(prefix, ("svc_a", "svc_b"), 5).service_scores == (
        baseline.rank(prefix.iloc[:6], ("svc_a", "svc_b"), 5).service_scores
    )
    assert baseline.rank(prefix, ("svc_a", "svc_b"), 5).margin > 0


def _split_fixture() -> list[IncidentBundle]:
    bundles = []
    for system in ("ob", "ss"):
        for fault in ("cpu", "mem"):
            for service in range(5):
                for repeat in range(3):
                    cid = f"{system}-{fault}-{service}-{repeat}"
                    record = IncidentRecord(cid, system, pd.DataFrame(), ())
                    oracle = IncidentOracle(cid, system, fault, f"svc_{service}", 1)
                    bundles.append(IncidentBundle(record, oracle))
    return bundles


def _verify_partition(bundles, split, grouped: bool) -> None:
    groups = {name: {scenario_key(b) for b in items} for name, items in split.items()}
    ids = {name: [b.record.case_id for b in items] for name, items in split.items()}
    assert Counter(cid for values in ids.values() for cid in values) == Counter(
        b.record.case_id for b in bundles
    )
    for left, right in combinations(ids, 2):
        assert set(ids[left]).isdisjoint(ids[right])
        if grouped:
            assert groups[left].isdisjoint(groups[right])


def test_split_regimes_are_deterministic_and_use_distinct_units() -> None:
    bundles = _split_fixture()
    for splitter, grouped in ((split_incidents_stratified, False), (split_incidents_grouped, True)):
        first = splitter(bundles, seed=42)
        second = splitter(reversed(bundles), seed=42)
        third = splitter(bundles, seed=43)
        _verify_partition(bundles, first, grouped)
        ids = lambda split: {key: [b.record.case_id for b in values] for key, values in split.items()}
        assert ids(first) == ids(second)
        assert ids(first) != ids(third)
        if grouped:
            assert [len(items) for items in first.values()] == [36, 12, 12]
            assert [len({scenario_key(b) for b in items}) for items in first.values()] == [12, 4, 4]
        else:
            assert {scenario_key(b) for b in first["train"]} & {scenario_key(b) for b in first["test"]}
    assert not split_incidents_grouped(bundles, train_ratio=0.8, val_ratio=0.2)["test"]
    with pytest.raises(ValueError, match="Split ratios"):
        split_incidents_grouped(bundles, train_ratio=np.nan)
    with pytest.raises(ValueError, match="Split ratios"):
        split_incidents_stratified(bundles, train_ratio=0.8, val_ratio=0.4)


def test_leave_one_system_out_is_exclusive_and_checks_feasibility() -> None:
    bundles = _split_fixture()
    for held_out in ("ob", "ss"):
        split = split_leave_one_system_out(reversed(bundles), held_out, seed=42)
        _verify_partition(bundles, split, grouped=True)
        assert [len(items) for items in split.values()] == [24, 6, 30]
        assert {b.record.system_id for b in split["test"]} == {held_out}
        assert {b.record.system_id for b in split["train"] + split["val"]}.isdisjoint({held_out})
    with pytest.raises(ValueError, match="at least one other"):
        split_leave_one_system_out(bundles, "missing")
    with pytest.raises(ValueError, match="Insufficient development scenarios"):
        split_leave_one_system_out([bundles[0], bundles[-1]], "ss")
    # One group per development stratum can still support grouped two-way splitting.
    sparse = [bundles[0], bundles[15], bundles[-1]]
    split = split_leave_one_system_out(sparse, "ss")
    _verify_partition(sparse, split, grouped=True)
    assert [len(items) for items in split.values()] == [1, 1, 1]
