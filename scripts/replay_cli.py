"""Thin CLI incident replay artifact outputting transparent JSON/CSV decision traces."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict
from pathlib import Path

from src.baselines.ranking import RobustMADBaseline
from src.data.rcaeval_adapter import load_rcaeval_suite
from src.policies.decision_policy import ConfidenceCalibrator, run_sequential_policy
from src.replay.causal_gate import CausalTelemetryGate, detect_causal_alert_onset


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay a single RCAEval incident causally and emit decision trace.")
    parser.add_argument("--suite", type=str, default="RE1-OB", help="Suite folder under data/raw/rcaeval/")
    parser.add_argument("--case-index", type=int, default=0, help="Index of case to replay")
    parser.add_argument("--theta", type=float, default=0.60, help="Confidence threshold")
    parser.add_argument("--out-dir", type=str, default="artifacts/traces", help="Output directory for JSON/CSV traces")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    suite_dir = repo_root / "data" / "raw" / "rcaeval" / args.suite
    bundles, _ = load_rcaeval_suite(suite_dir, args.suite, max_cases=args.case_index + 1)
    if args.case_index >= len(bundles):
        raise IndexError(f"case-index {args.case_index} out of range (loaded {len(bundles)})")

    bundle = bundles[args.case_index]
    gate = CausalTelemetryGate(simulated_ingestion_delay=0.0)
    baseline = RobustMADBaseline()
    anchor = detect_causal_alert_onset(
        bundle.record,
        min_baseline_points=120,
        z_threshold=6.0,
        min_anomalous_cols=2,
        consecutive_steps=1,
        baseline_window=120,
        recent_window=5,
        exclude_cumulative=True,
    )
    if anchor is None:
        anchor = float(bundle.record.telemetry["event_time"].iloc[min(120, len(bundle.record.telemetry) - 1)])

    horizons = [10.0, 30.0, 60.0, 120.0, 300.0]
    rankings = {
        h: baseline.rank(gate.slice_prefix(bundle.record, anchor + h), bundle.record.candidate_services, anchor)
        for h in horizons
    }
    calibrator = ConfidenceCalibrator()
    outcome = run_sequential_policy(bundle.record.case_id, horizons, rankings, calibrator, theta=args.theta)

    out_dir = repo_root / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{bundle.record.case_id}_trace.json"
    csv_path = out_dir / f"{bundle.record.case_id}_trace.csv"

    payload = {
        "case_id": bundle.record.case_id,
        "system_id": bundle.record.system_id,
        "anchor_time": anchor,
        "final_action": outcome.action,
        "decision_horizon_sec": outcome.decision_horizon_sec,
        "top_5_predicted": outcome.predicted_ranking[:5],
        "ground_truth_service_for_audit_only": bundle.oracle.root_cause_service,
        "steps": [asdict(s) for s in outcome.trace],
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["horizon_sec", "action", "calibrated_confidence", "top_service", "margin", "records_processed", "reason"],
        )
        writer.writeheader()
        for s in outcome.trace:
            writer.writerow(
                {
                    "horizon_sec": s.horizon_sec,
                    "action": s.action,
                    "calibrated_confidence": round(s.calibrated_confidence, 4),
                    "top_service": s.top_service,
                    "margin": round(s.margin, 4),
                    "records_processed": s.records_processed,
                    "reason": s.reason,
                }
            )
    print(f"Wrote {json_path} and {csv_path}")


if __name__ == "__main__":
    main()
