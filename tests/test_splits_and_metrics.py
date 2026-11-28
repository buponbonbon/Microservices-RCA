"""Tests for incident-level splitting, evaluation metrics, and sequential policies."""

from __future__ import annotations

import pandas as pd

from src.baselines.ranking import RankingResult
from src.data.rcaeval_adapter import IncidentBundle, IncidentOracle, IncidentRecord, split_incidents_stratified
from src.evaluation.metrics import (
    accuracy_at_k,
    avg_at_5,
    brier_score,
    mrr_score,
    paired_bootstrap_ci,
    summarize_latency,
)
from src.policies.decision_policy import ConfidenceCalibrator, run_sequential_policy


def _dummy_bundle(idx: int, sys_id: str, fault: str) -> IncidentBundle:
    cid = f"{sys_id}_{fault}_{idx}"
    rec = IncidentRecord(
        case_id=cid,
        system_id=sys_id,
        telemetry=pd.DataFrame({"event_time": [1.0, 2.0], "svc_cpu": [0.1, 0.2]}),
        candidate_services=("svc",),
    )
    ora = IncidentOracle(
        case_id=cid,
        system_id=sys_id,
        fault_family=fault,
        root_cause_service="svc",
        fault_injection_time=1.5,
    )
    return IncidentBundle(record=rec, oracle=ora)


def test_incident_split_disjoint() -> None:
    bundles = [_dummy_bundle(i, "ob", "cpu") for i in range(10)] + [
        _dummy_bundle(i, "ss", "mem") for i in range(10)
    ]
    splits = split_incidents_stratified(bundles, train_ratio=0.5, val_ratio=0.25, seed=42)
    train_ids = {b.record.case_id for b in splits["train"]}
    val_ids = {b.record.case_id for b in splits["val"]}
    test_ids = {b.record.case_id for b in splits["test"]}
    assert train_ids.isdisjoint(val_ids)
    assert train_ids.isdisjoint(test_ids)
    assert val_ids.isdisjoint(test_ids)
    assert len(train_ids | val_ids | test_ids) == 20


def test_metrics_exact() -> None:
    ranking = ["b", "a", "c", "d", "e"]
    assert accuracy_at_k(ranking, "a", 1) == 0.0
    assert accuracy_at_k(ranking, "a", 3) == 1.0
    assert mrr_score(ranking, "a") == 0.5
    assert avg_at_5(ranking, "a") == 0.8
    assert brier_score([1.0, 0.0], [1, 0]) == 0.0
    ci = paired_bootstrap_ci([1.0, 1.0, 1.0], [0.0, 0.0, 0.0], n_resamples=200, seed=42)
    assert ci["mean_diff"] == 1.0
    assert ci["ci_low"] == 1.0 and ci["ci_high"] == 1.0
    lat = summarize_latency([10.0, 20.0, 30.0])
    assert lat["p50"] == 20.0


def test_sequential_policy_stop_and_abstain() -> None:
    cal = ConfidenceCalibrator()
    cal._fallback_prior = 0.8
    r10 = RankingResult(["svc_a", "svc_b"], {"svc_a": 5.0, "svc_b": 1.0}, 5.0, 4.0, 0.01, 50)
    r30 = RankingResult(["svc_a", "svc_b"], {"svc_a": 6.0, "svc_b": 1.0}, 6.0, 5.0, 0.01, 70)
    out_stop = run_sequential_policy("c1", [10.0, 30.0], {10.0: r10, 30.0: r30}, cal, theta=0.7, min_margin=1.0, stability_steps=2)
    assert out_stop.action == "STOP"
    assert out_stop.decision_horizon_sec == 30.0

    out_abs = run_sequential_policy("c2", [10.0, 30.0], {10.0: r10, 30.0: r30}, cal, theta=0.95, min_margin=1.0, stability_steps=1)
    assert out_abs.action == "ABSTAIN"
    assert out_abs.decision_horizon_sec == 30.0
