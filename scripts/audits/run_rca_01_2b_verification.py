"""Reproducible verification script for RCA-01.2B targeted audit closure.

Read-only with respect to production code and existing artifacts.
Outputs:
  - artifacts/audits/RCA-01.2B_evidence.json (strict JSON, allow_nan=False)
  - artifacts/audits/RCA-01.2B_policy_outcomes.csv
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from src.baselines.ranking import NSigmaBaseline, RobustMADBaseline
from src.data.rcaeval_adapter import (
    IncidentBundle,
    IncidentRecord,
    load_rcaeval_suite,
    split_incidents_stratified,
)
from src.evaluation.metrics import accuracy_at_k, brier_score, paired_bootstrap_ci
from src.policies.decision_policy import (
    ConfidenceCalibrator,
    run_fixed_window_policy,
    run_sequential_policy,
)
from src.replay.causal_gate import CausalTelemetryGate, detect_causal_alert_onset


def inspect_triggering_cols(
    record: IncidentRecord,
    t_det: float,
    z_threshold: float = 6.0,
    min_baseline_points: int = 120,
    baseline_window: int = 120,
    recent_window: int = 5,
    exclude_cumulative: bool = True,
) -> tuple[list[str], dict[str, dict[str, bool]]]:
    df = record.telemetry
    times = df["event_time"].to_numpy()
    feature_cols = [c for c in df.columns if c != "event_time"]
    if exclude_cumulative:
        non_cum = [c for c in feature_cols if not c.lower().endswith("total") and "-total" not in c.lower()]
        if non_cum:
            feature_cols = non_cum

    sub = df[feature_cols].astype(float)
    win = max(10, min(baseline_window, len(df) - 1))
    min_p = max(5, min(min_baseline_points // 2, win))
    rec_w = max(1, recent_window)

    rmed = sub.rolling(win, min_periods=min_p).median().shift(rec_w)
    rmad = (sub - rmed).abs().rolling(win, min_periods=min_p).median().shift(rec_w)
    rstd = sub.rolling(win, min_periods=min_p).std().shift(rec_w)

    rmed_arr = rmed.to_numpy()
    rmad_arr = rmad.to_numpy()
    rstd_arr = rstd.to_numpy()

    scale = np.where(rmad_arr > 1e-6, 1.4826 * rmad_arr, rstd_arr)
    floor = np.maximum(1e-3, 0.05 * np.abs(rmed_arr))
    scale = np.maximum(scale, floor)

    rec_med = sub.rolling(rec_w, min_periods=1).median().to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.abs((rec_med - rmed_arr) / scale)

    idx_matches = np.where(times == t_det)[0]
    if len(idx_matches) == 0:
        return [], {}
    idx = int(idx_matches[0])
    trig = [feature_cols[j] for j in range(len(feature_cols)) if np.isfinite(z[idx, j]) and z[idx, j] >= z_threshold]

    # Check monotonicity of triggering columns up to idx (to distinguish cumulative counters vs gauges)
    mono_info: dict[str, dict[str, bool]] = {}
    for col in trig:
        vals = sub[col].iloc[: idx + 1].dropna().to_numpy()
        if len(vals) >= 2:
            diffs = np.diff(vals)
            is_non_decreasing = bool(np.all(diffs >= -1e-9))
            has_decreases = bool(np.any(diffs < -1e-9))
        else:
            is_non_decreasing = False
            has_decreases = False
        mono_info[col] = {"non_decreasing": is_non_decreasing, "has_decreases": has_decreases}
    return trig, mono_info


def main() -> None:
    raw_root = REPO_ROOT / "data" / "raw" / "rcaeval"
    all_bundles: list[IncidentBundle] = []
    for suite_name in ("RE1-OB", "RE1-SS"):
        bundles, failed = load_rcaeval_suite(raw_root / suite_name, suite_name)
        assert len(failed) == 0
        all_bundles.extend(bundles)

    splits = split_incidents_stratified(all_bundles, train_ratio=0.5, val_ratio=0.25, seed=42)
    split_by_id: dict[str, str] = {}
    for sname, sbundles in splits.items():
        for b in sbundles:
            split_by_id[b.record.case_id] = sname

    horizons = [10.0, 30.0, 60.0, 120.0, 300.0]

    # --- Task 1 & 2: Pre-injection alerts breakdown & triggering metric classification ---
    early_by_split = Counter()
    total_by_split = Counter()
    early_by_sys_split: dict[str, Counter] = defaultdict(Counter)
    early_by_fault_split: dict[str, Counter] = defaultdict(Counter)

    horizon_strictly_before = Counter()
    horizon_exactly_at = Counter()
    horizon_after_or_at = Counter()

    metric_type_counts = Counter()
    metric_type_non_decreasing = Counter()
    metric_type_has_decreases = Counter()

    alert_onsets: dict[str, float | None] = {}
    alert_status: dict[str, str] = {}
    missed_cases_details = []
    nonfinite_ts_details = []

    for b in all_bundles:
        cid = b.record.case_id
        sname = split_by_id[cid]
        total_by_split[sname] += 1
        df = b.record.telemetry
        t_raw = df["event_time"].to_numpy(dtype=float)
        t_fin = t_raw[np.isfinite(t_raw)]
        inj = b.oracle.fault_injection_time

        # Task 3: Check non-finite timestamps
        n_nan_t = int(np.isnan(t_raw).sum())
        if n_nan_t > 0:
            dup_fin = int(len(t_fin) - len(np.unique(t_fin)))
            diffs_fin = np.diff(t_fin)
            nonfinite_ts_details.append({
                "case_id": cid,
                "system_id": b.oracle.system_id,
                "fault_family": b.oracle.fault_family,
                "root_cause_service": b.oracle.root_cause_service,
                "total_rows": int(len(t_raw)),
                "finite_rows": int(len(t_fin)),
                "nan_timestamp_rows": n_nan_t,
                "duplicate_finite_timestamps": dup_fin,
                "t_fin_min": float(t_fin[0]),
                "t_fin_max": float(t_fin[-1]),
                "inject_time": float(inj),
                "inject_inside_finite_coverage": bool(t_fin[0] <= inj <= t_fin[-1]),
                "pre_inject_finite_sec": float(inj - t_fin[0]),
                "post_inject_finite_sec": float(t_fin[-1] - inj),
                "dt_finite_min": float(np.min(diffs_fin)),
                "dt_finite_median": float(np.median(diffs_fin)),
                "dt_finite_max": float(np.max(diffs_fin)),
            })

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
        alert_onsets[cid] = t_det

        if t_det is None:
            alert_status[cid] = "missed"
            fb30 = float(df["event_time"].iloc[min(30, len(df) - 1)])
            fb120 = float(df["event_time"].iloc[min(120, len(df) - 1)])
            missed_cases_details.append({
                "case_id": cid,
                "split": sname,
                "system_id": b.oracle.system_id,
                "fault_family": b.oracle.fault_family,
                "root_cause_service": b.oracle.root_cause_service,
                "inject_time": float(inj),
                "fallback_iloc30_minus_inject_sec": float(fb30 - inj),
                "fallback_iloc120_minus_inject_sec": float(fb120 - inj),
            })
        elif t_det < inj:
            alert_status[cid] = "early_false_alarm"
            early_by_split[sname] += 1
            early_by_sys_split[sname][b.oracle.system_id] += 1
            early_by_fault_split[sname][b.oracle.fault_family] += 1

            for h in horizons:
                end_t = t_det + h
                if end_t < inj:
                    horizon_strictly_before[h] += 1
                elif end_t == inj:
                    horizon_exactly_at[h] += 1
                else:
                    horizon_after_or_at[h] += 1

            trig, mono_info = inspect_triggering_cols(b.record, t_det)
            for col in trig:
                mtype = col.split("_", 1)[1] if "_" in col else col
                metric_type_counts[mtype] += 1
                if mono_info[col]["non_decreasing"]:
                    metric_type_non_decreasing[mtype] += 1
                if mono_info[col]["has_decreases"]:
                    metric_type_has_decreases[mtype] += 1
        else:
            alert_status[cid] = "post_inject"

    top_metric_classification = []
    for mtype, cnt in metric_type_counts.most_common(10):
        top_metric_classification.append({
            "metric_type": mtype,
            "trigger_count": int(cnt),
            "strictly_non_decreasing_cases": int(metric_type_non_decreasing[mtype]),
            "has_decreases_cases": int(metric_type_has_decreases[mtype]),
        })

    # --- Task 4: Detector Prefix Invariance (Truncated vs Complete) ---
    trunc_checks_real = []
    # Pick 10 diverse real incidents (4 early, 4 post, 2 with NaN timestamps)
    sample_bundles = (
        [b for b in all_bundles if alert_status[b.record.case_id] == "early_false_alarm"][:4]
        + [b for b in all_bundles if alert_status[b.record.case_id] == "post_inject"][:4]
        + [b for b in all_bundles if np.isnan(b.record.telemetry["event_time"]).any()][:2]
    )
    for b in sample_bundles:
        t_full = detect_causal_alert_onset(
            b.record, min_baseline_points=120, z_threshold=6.0, min_anomalous_cols=2,
            consecutive_steps=1, baseline_window=120, recent_window=5, exclude_cumulative=True,
        )
        if t_full is not None:
            df_trunc = b.record.telemetry[b.record.telemetry["event_time"] <= t_full].copy()
            rec_trunc = IncidentRecord(b.record.case_id, b.record.system_id, df_trunc, b.record.candidate_services)
            t_trunc = detect_causal_alert_onset(
                rec_trunc, min_baseline_points=120, z_threshold=6.0, min_anomalous_cols=2,
                consecutive_steps=1, baseline_window=120, recent_window=5, exclude_cumulative=True,
            )
            trunc_checks_real.append({
                "case_id": b.record.case_id,
                "t_full": float(t_full),
                "t_trunc_at_det": float(t_trunc) if t_trunc is not None else None,
                "invariant": t_trunc == t_full,
            })

    # Synthetic edge cases for detector
    synth_edge_results = {}
    # Edge 1: short series (<= min_baseline_points)
    df_short = pd.DataFrame({"event_time": np.arange(50, dtype=float), "a_cpu": np.ones(50), "b_cpu": np.ones(50)})
    synth_edge_results["short_series_returns_none"] = (
        detect_causal_alert_onset(IncidentRecord("s1", "sys", df_short, ("a", "b")), min_baseline_points=120) is None
    )
    # Edge 2: constant series
    df_const = pd.DataFrame({"event_time": np.arange(200, dtype=float), "a_cpu": np.ones(200), "b_cpu": np.ones(200)})
    synth_edge_results["constant_series_returns_none"] = (
        detect_causal_alert_onset(IncidentRecord("s2", "sys", df_const, ("a", "b")), min_baseline_points=120) is None
    )
    # Edge 3: truncation before onset returns None
    rng = np.random.default_rng(7)
    df_spike = pd.DataFrame({
        "event_time": np.arange(200, dtype=float),
        "a_cpu": np.concatenate([rng.normal(0, 1, 150), rng.normal(20, 1, 50)]),
        "a_mem": np.concatenate([rng.normal(0, 1, 150), rng.normal(20, 1, 50)]),
    })
    t_spike_full = detect_causal_alert_onset(IncidentRecord("s3", "sys", df_spike, ("a",)), min_baseline_points=120, z_threshold=6.0, min_anomalous_cols=2)
    df_spike_pre = df_spike[df_spike["event_time"] < 150.0].copy()
    t_spike_pre = detect_causal_alert_onset(IncidentRecord("s3", "sys", df_spike_pre, ("a",)), min_baseline_points=120, z_threshold=6.0, min_anomalous_cols=2)
    synth_edge_results["spike_detected_at_or_after_150"] = bool(t_spike_full is not None and t_spike_full >= 150.0)
    synth_edge_results["truncated_before_spike_returns_none"] = t_spike_pre is None

    # --- Task 5: Scenario-grouped splitting feasibility ---
    scenarios: dict[tuple[str, str, str], list[IncidentBundle]] = defaultdict(list)
    for b in all_bundles:
        scenarios[(b.oracle.system_id, b.oracle.root_cause_service, b.oracle.fault_family)].append(b)
    rng_grp = np.random.default_rng(42)
    # Stratify scenarios by (system_id, fault_family) -> 5 services per (system, fault_family)
    # With 5 scenarios per (system, fault_family): 3 train, 1 val, 1 test -> 30 train, 10 val, 10 test scenarios (150/50/50 incidents)
    grp_splits: dict[str, list[IncidentBundle]] = {"train": [], "val": [], "test": []}
    by_sys_fault: dict[tuple[str, str], list[tuple[str, str, str]]] = defaultdict(list)
    for sc_key in sorted(scenarios.keys()):
        by_sys_fault[(sc_key[0], sc_key[2])].append(sc_key)
    for sf_key in sorted(by_sys_fault.keys()):
        sc_list = list(by_sys_fault[sf_key])
        perm = rng_grp.permutation(len(sc_list))
        for pos, idx in enumerate(perm):
            target = "train" if pos < 3 else ("val" if pos == 3 else "test")
            grp_splits[target].extend(scenarios[sc_list[idx]])

    grp_scenario_sets = {
        k: {(b.oracle.system_id, b.oracle.root_cause_service, b.oracle.fault_family) for b in v}
        for k, v in grp_splits.items()
    }

    # --- Task 7: Export per-incident policy outcomes for RCA-01.1 verification ---
    gate = CausalTelemetryGate(simulated_ingestion_delay=0.0)

    def _anchor(b: IncidentBundle) -> float:
        td = alert_onsets[b.record.case_id]
        if td is not None:
            return td
        return float(b.record.telemetry["event_time"].iloc[min(30, len(b.record.telemetry) - 1)])

    policy_csv_rows = []
    for bl in (NSigmaBaseline(), RobustMADBaseline()):
        val_r, val_y3 = [], []
        for b in splits["val"]:
            anc = _anchor(b)
            for h in horizons:
                r = bl.rank(gate.slice_prefix(b.record, anc + h), b.record.candidate_services, anc)
                val_r.append(r)
                val_y3.append(int(accuracy_at_k(r.ranked_services, b.oracle.root_cause_service, 3)))
        cal3 = ConfidenceCalibrator()
        cal3.fit(val_r, val_y3)

        for b in splits["test"]:
            anc = _anchor(b)
            ranks_h = {
                h: bl.rank(gate.slice_prefix(b.record, anc + h), b.record.candidate_services, anc)
                for h in horizons
            }
            fixed_o = run_fixed_window_policy(b.record.case_id, horizons, ranks_h, cal3, 300.0)
            seq_o = run_sequential_policy(
                b.record.case_id, horizons, ranks_h, cal3, theta=0.60, min_margin=0.2, stability_steps=2
            )
            raw_ac1 = float(accuracy_at_k(seq_o.predicted_ranking, b.oracle.root_cause_service, 1))
            uncond_ac1 = raw_ac1 if seq_o.action == "STOP" else 0.0
            td = alert_onsets[b.record.case_id]
            policy_csv_rows.append({
                "baseline": bl.name,
                "case_id": b.record.case_id,
                "system_id": b.oracle.system_id,
                "fault_family": b.oracle.fault_family,
                "root_cause_service": b.oracle.root_cause_service,
                "alert_status": alert_status[b.record.case_id],
                "det_minus_inject_sec": round(float(td - b.oracle.fault_injection_time), 3) if td is not None else "",
                "fixed_tmax_top1": fixed_o.predicted_ranking[0] if fixed_o.predicted_ranking else "",
                "fixed_tmax_ac1": float(accuracy_at_k(fixed_o.predicted_ranking, b.oracle.root_cause_service, 1)),
                "seq_action": seq_o.action,
                "seq_horizon_sec": float(seq_o.decision_horizon_sec),
                "seq_top1": seq_o.predicted_ranking[0] if seq_o.predicted_ranking else "",
                "seq_top3": ";".join(seq_o.predicted_ranking[:3]),
                "seq_raw_ac1_buggy": raw_ac1,
                "seq_unconditional_ac1": uncond_ac1,
                "seq_calibrated_confidence_top3": round(float(seq_o.calibrated_confidence), 6),
            })

    csv_path = REPO_ROOT / "artifacts" / "audits" / "RCA-01.2B_policy_outcomes.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(policy_csv_rows[0].keys()))
        writer.writeheader()
        writer.writerows(policy_csv_rows)

    evidence = {
        "audit_id": "RCA-01.2B",
        "baseline_commit": "826c52cf79033f0d3647f0fb4061b40010488a3d",
        "task1_pre_injection_breakdown": {
            "total_pre_injection_alerts": int(sum(early_by_split.values())),
            "by_split": {k: {"early": int(early_by_split[k]), "total": int(total_by_split[k])} for k in ("train", "val", "test")},
            "by_split_and_system": {k: dict(early_by_sys_split[k]) for k in ("train", "val", "test")},
            "by_split_and_fault_family": {k: dict(early_by_fault_split[k]) for k in ("train", "val", "test")},
            "horizon_completion_relative_to_inject": {
                str(int(h)): {
                    "strictly_before_inject": int(horizon_strictly_before[h]),
                    "exactly_at_inject": int(horizon_exactly_at[h]),
                    "at_or_before_inject_total": int(horizon_strictly_before[h] + horizon_exactly_at[h]),
                    "after_inject": int(horizon_after_or_at[h]),
                }
                for h in horizons
            },
        },
        "task2_triggering_metric_classification": top_metric_classification,
        "task3_nonfinite_timestamp_incidents": nonfinite_ts_details,
        "task4_detector_prefix_invariance": {
            "real_incidents_tested": len(trunc_checks_real),
            "real_incidents_all_invariant": all(r["invariant"] for r in trunc_checks_real),
            "real_incidents_details": trunc_checks_real,
            "synthetic_edge_cases": synth_edge_results,
        },
        "task5_scenario_grouped_split_feasibility": {
            "distinct_scenarios": len(scenarios),
            "incident_counts": {k: len(v) for k, v in grp_splits.items()},
            "scenario_counts": {k: len(v) for k, v in grp_scenario_sets.items()},
            "train_test_scenario_overlap": len(grp_scenario_sets["train"] & grp_scenario_sets["test"]),
            "val_test_scenario_overlap": len(grp_scenario_sets["val"] & grp_scenario_sets["test"]),
            "test_fault_families": dict(Counter(b.oracle.fault_family for b in grp_splits["test"])),
            "test_systems": dict(Counter(b.oracle.system_id for b in grp_splits["test"])),
        },
        "task6_missed_alerts_and_ingestion_delay": {
            "missed_alerts_count": len(missed_cases_details),
            "missed_cases": missed_cases_details,
            "detector_has_ingestion_delay_param": False,
        },
        "task7_policy_outcomes_csv": "artifacts/audits/RCA-01.2B_policy_outcomes.csv",
        "task7_row_count": len(policy_csv_rows),
    }

    ev_path = REPO_ROOT / "artifacts" / "audits" / "RCA-01.2B_evidence.json"
    ev_path.write_text(json.dumps(evidence, indent=2, allow_nan=False), encoding="utf-8")
    print("Wrote strict JSON and CSV successfully.")


if __name__ == "__main__":
    main()
