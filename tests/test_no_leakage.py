"""Automated anti-leakage tests: no future data, no oracle leakage, causal invariance."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.baselines.ranking import NSigmaBaseline, RobustMADBaseline
from src.data.rcaeval_adapter import IncidentRecord
from src.replay.causal_gate import CausalTelemetryGate, detect_causal_alert_onset


def _make_synthetic_record(n_rows: int = 100, anomaly_idx: int = 60) -> IncidentRecord:
    rng = np.random.default_rng(7)
    times = np.arange(n_rows, dtype=float)
    svc_a = rng.normal(0.0, 1.0, size=n_rows)
    svc_b = rng.normal(0.0, 1.0, size=n_rows)
    # Inject strong anomaly on svc_a starting at anomaly_idx
    svc_a[anomaly_idx:] += 12.0
    df = pd.DataFrame({"event_time": times, "svc_a_cpu": svc_a, "svc_a_mem": svc_a * 0.9, "svc_b_cpu": svc_b})
    return IncidentRecord(
        case_id="synthetic_001",
        system_id="synthetic",
        telemetry=df,
        candidate_services=("svc_a", "svc_b"),
        has_arrival_time=False,
    )


def test_incident_record_has_no_oracle_fields() -> None:
    rec = _make_synthetic_record()
    for forbidden in ("root_cause_service", "fault_injection_time", "fault_family"):
        assert not hasattr(rec, forbidden), f"IncidentRecord must not expose {forbidden}"


def test_causal_gate_excludes_future_rows() -> None:
    rec = _make_synthetic_record()
    gate = CausalTelemetryGate(simulated_ingestion_delay=5.0)
    prefix = gate.slice_prefix(rec, decision_time=50.0)
    assert prefix["event_time"].max() <= 45.0
    assert (prefix["event_time"] + 5.0 <= 50.0).all()


def test_causal_alert_detector_invariant_to_future_corruption() -> None:
    rec = _make_synthetic_record(n_rows=100, anomaly_idx=60)
    t_orig = detect_causal_alert_onset(rec, min_baseline_points=30, z_threshold=4.0, min_anomalous_cols=2)
    assert t_orig is not None
    assert t_orig >= 60.0

    # Corrupt everything strictly after t_orig
    df_mut = rec.telemetry.copy()
    df_mut.loc[df_mut["event_time"] > t_orig, "svc_b_cpu"] = 99999.0
    rec_mut = IncidentRecord(
        case_id=rec.case_id,
        system_id=rec.system_id,
        telemetry=df_mut,
        candidate_services=rec.candidate_services,
        has_arrival_time=False,
    )
    t_mut = detect_causal_alert_onset(rec_mut, min_baseline_points=30, z_threshold=4.0, min_anomalous_cols=2)
    assert t_mut == t_orig


def test_baselines_invariant_to_future_after_gate() -> None:
    rec = _make_synthetic_record(n_rows=100, anomaly_idx=50)
    gate = CausalTelemetryGate(simulated_ingestion_delay=0.0)
    decision_time = 65.0
    prefix1 = gate.slice_prefix(rec, decision_time)

    df_mut = rec.telemetry.copy()
    df_mut.loc[df_mut["event_time"] > decision_time, "svc_b_cpu"] = 1e6
    rec_mut = IncidentRecord(
        case_id=rec.case_id,
        system_id=rec.system_id,
        telemetry=df_mut,
        candidate_services=rec.candidate_services,
        has_arrival_time=False,
    )
    prefix2 = gate.slice_prefix(rec_mut, decision_time)

    for baseline in (NSigmaBaseline(), RobustMADBaseline()):
        r1 = baseline.rank(prefix1, rec.candidate_services, anchor_time=50.0)
        r2 = baseline.rank(prefix2, rec.candidate_services, anchor_time=50.0)
        assert r1.ranked_services == r2.ranked_services
        assert r1.service_scores == r2.service_scores
        assert r1.ranked_services[0] == "svc_a"
