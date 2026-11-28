"""Transparent pilot experiment runner for Plans A, B, and C on RCAEval subsets.

Enforces incident-level splits, causal prefix slicing, validation-only calibration,
paired 95% incident-level bootstrap CIs, and deterministic manifest logging.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import psutil

from src.baselines.ranking import NSigmaBaseline, RobustMADBaseline
from src.data.rcaeval_adapter import IncidentBundle, load_rcaeval_suite, split_incidents_stratified
from src.evaluation.metrics import (
    accuracy_at_k,
    avg_at_5,
    brier_score,
    mrr_score,
    paired_bootstrap_ci,
    summarize_latency,
)
from src.policies.decision_policy import (
    ConfidenceCalibrator,
    run_fixed_window_policy,
    run_sequential_policy,
)
from src.replay.causal_gate import CausalTelemetryGate, detect_causal_alert_onset


def evaluate_suite_pilot(
    bundles: list[IncidentBundle],
    horizon_grid: list[float],
    seed: int = 42,
) -> dict:
    splits = split_incidents_stratified(bundles, train_ratio=0.5, val_ratio=0.25, seed=seed)
    gate = CausalTelemetryGate(simulated_ingestion_delay=0.0)
    baselines = [NSigmaBaseline(), RobustMADBaseline()]

    # Detect causal alert onsets for all incidents (and track missed / early false alarms)
    alert_onsets: dict[str, float | None] = {}
    early_false_alarms = 0
    post_inject_delays: list[float] = []
    for b in bundles:
        t_det = detect_causal_alert_onset(
            b.record,
            min_baseline_points=120,
            z_threshold=6.0,
            min_anomalous_cols=2,
            consecutive_steps=1,
            baseline_window=120,
            recent_window=5,
            exclude_cumulative=True,
        )
        alert_onsets[b.record.case_id] = t_det
        if t_det is not None:
            diff = t_det - b.oracle.fault_injection_time
            if diff < 0:
                early_false_alarms += 1
            else:
                post_inject_delays.append(diff)

    missed_alerts = sum(1 for v in alert_onsets.values() if v is None)

    results: dict = {
        "cohort": {
            "total_cases": len(bundles),
            "train_cases": len(splits["train"]),
            "val_cases": len(splits["val"]),
            "test_cases": len(splits["test"]),
            "missed_causal_alerts": missed_alerts,
            "early_false_alarm_alerts": early_false_alarms,
            "post_inject_detection_delay_sec": {
                "count": len(post_inject_delays),
                "median": float(np.median(post_inject_delays)) if post_inject_delays else None,
                "p95": float(np.percentile(post_inject_delays, 95)) if post_inject_delays else None,
            },
            "systems": sorted({b.record.system_id for b in bundles}),
        },
        "horizon_grid_sec": horizon_grid,
        "baselines": {},
    }

    for baseline in baselines:
        # Precompute rankings on val and test under causal alert anchor (fallback to earliest event_time+30 if missed)
        def _anchor(b: IncidentBundle, use_oracle: bool = False) -> float:
            if use_oracle:
                return b.oracle.fault_injection_time
            t_det = alert_onsets[b.record.case_id]
            if t_det is not None:
                return t_det
            return float(b.record.telemetry["event_time"].iloc[min(30, len(b.record.telemetry) - 1)])

        # Fit calibrator strictly on validation incidents (across horizons)
        val_rankings = []
        val_labels = []
        for b in splits["val"]:
            anc = _anchor(b, use_oracle=False)
            for h in horizon_grid:
                pref = gate.slice_prefix(b.record, anc + h)
                r = baseline.rank(pref, b.record.candidate_services, anc)
                val_rankings.append(r)
                val_labels.append(int(accuracy_at_k(r.ranked_services, b.oracle.root_cause_service, 3)))

        calibrator = ConfidenceCalibrator()
        calibrator.fit(val_rankings, val_labels)

        # Evaluate test incidents
        test_bundles = splits["test"]
        plan_b_curves: dict[str, dict] = {}
        test_rankings_causal: dict[str, dict[float, object]] = {b.record.case_id: {} for b in test_bundles}
        test_rankings_oracle: dict[str, dict[float, object]] = {b.record.case_id: {} for b in test_bundles}

        for b in test_bundles:
            anc_c = _anchor(b, use_oracle=False)
            anc_o = _anchor(b, use_oracle=True)
            for h in horizon_grid:
                pref_c = gate.slice_prefix(b.record, anc_c + h)
                test_rankings_causal[b.record.case_id][h] = baseline.rank(pref_c, b.record.candidate_services, anc_c)
                pref_o = gate.slice_prefix(b.record, anc_o + h)
                test_rankings_oracle[b.record.case_id][h] = baseline.rank(pref_o, b.record.candidate_services, anc_o)

        for h in horizon_grid:
            ac1_c = [accuracy_at_k(test_rankings_causal[b.record.case_id][h].ranked_services, b.oracle.root_cause_service, 1) for b in test_bundles]
            ac3_c = [accuracy_at_k(test_rankings_causal[b.record.case_id][h].ranked_services, b.oracle.root_cause_service, 3) for b in test_bundles]
            mrr_c = [mrr_score(test_rankings_causal[b.record.case_id][h].ranked_services, b.oracle.root_cause_service) for b in test_bundles]
            ac1_o = [accuracy_at_k(test_rankings_oracle[b.record.case_id][h].ranked_services, b.oracle.root_cause_service, 1) for b in test_bundles]
            plan_b_curves[str(h)] = {
                "causal_ac1": float(np.mean(ac1_c)),
                "causal_ac3": float(np.mean(ac3_c)),
                "causal_mrr": float(np.mean(mrr_c)),
                "oracle_anchor_ac1": float(np.mean(ac1_o)),
                "plan_c_anchor_bias_ac1": paired_bootstrap_ci(ac1_o, ac1_c, n_resamples=500, seed=seed),
            }

        # Plan A: Sequential STOP/WAIT/ABSTAIN vs Fixed-window at T_max
        t_max = max(horizon_grid)
        fixed_outcomes = [
            run_fixed_window_policy(b.record.case_id, horizon_grid, test_rankings_causal[b.record.case_id], calibrator, t_max)
            for b in test_bundles
        ]
        seq_outcomes = [
            run_sequential_policy(b.record.case_id, horizon_grid, test_rankings_causal[b.record.case_id], calibrator, theta=0.60, min_margin=0.2, stability_steps=2)
            for b in test_bundles
        ]

        fixed_ac1 = [accuracy_at_k(o.predicted_ranking, b.oracle.root_cause_service, 1) for o, b in zip(fixed_outcomes, test_bundles)]
        seq_ac1 = [accuracy_at_k(o.predicted_ranking, b.oracle.root_cause_service, 1) for o, b in zip(seq_outcomes, test_bundles)]
        fixed_lat = [o.decision_horizon_sec for o in fixed_outcomes]
        seq_lat = [o.decision_horizon_sec for o in seq_outcomes]
        seq_probs = [o.calibrated_confidence for o in seq_outcomes]
        seq_y3 = [int(accuracy_at_k(o.predicted_ranking, b.oracle.root_cause_service, 3)) for o, b in zip(seq_outcomes, test_bundles)]

        results["baselines"][baseline.name] = {
            "plan_b_horizon_curves": plan_b_curves,
            "plan_a_vs_fixed_tmax": {
                "fixed_tmax_ac1": float(np.mean(fixed_ac1)),
                "seq_ac1": float(np.mean(seq_ac1)),
                "seq_abstain_rate": float(np.mean([o.action == "ABSTAIN" for o in seq_outcomes])),
                "seq_coverage": float(np.mean([o.action == "STOP" for o in seq_outcomes])),
                "paired_ac1_diff_seq_minus_fixed": paired_bootstrap_ci(seq_ac1, fixed_ac1, n_resamples=500, seed=seed),
                "paired_latency_diff_seq_minus_fixed": paired_bootstrap_ci(seq_lat, fixed_lat, n_resamples=500, seed=seed),
                "seq_latency_stats": summarize_latency(seq_lat),
                "seq_brier_top3": brier_score(seq_probs, seq_y3),
            },
        }
    return results


def main() -> None:
    t_start = time.perf_counter()
    proc = psutil.Process()
    repo_root = Path(__file__).resolve().parents[1]
    raw_root = repo_root / "data" / "raw" / "rcaeval"

    all_bundles: list[IncidentBundle] = []
    all_failed: list[dict[str, str]] = []
    for suite_dir_name in ("RE1-OB", "RE1-SS"):
        sdir = raw_root / suite_dir_name
        if sdir.exists():
            bundles, failed = load_rcaeval_suite(sdir, suite_dir_name)
            all_bundles.extend(bundles)
            all_failed.extend(failed)

    if not all_bundles:
        raise RuntimeError(f"No RCAEval cases found under {raw_root}")

    pilot_results = evaluate_suite_pilot(all_bundles, horizon_grid=[10.0, 30.0, 60.0, 120.0, 300.0], seed=42)
    pilot_results["failed_cases_count"] = len(all_failed)
    pilot_results["failed_cases_sample"] = all_failed[:10]
    pilot_results["resource_usage"] = {
        "wall_clock_sec": round(time.perf_counter() - t_start, 3),
        "rss_mb": round(proc.memory_info().rss / (1024 * 1024), 2),
    }

    out_path = repo_root / "artifacts" / "pilots" / "pilot_rcaeval_re1.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(pilot_results, indent=2), encoding="utf-8")
    print(f"Wrote pilot results to {out_path}")


if __name__ == "__main__":
    main()
