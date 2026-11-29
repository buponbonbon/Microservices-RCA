"""Read-only RCA-01.3 artifact checks; optional synthetic checks use actual checkout imports.
Run from repo root: python scripts/audits/check_rca_01_3_artifacts.py
Print strict JSON to stdout; does not rerun raw dataset or overwrite any artifact.
"""
from pathlib import Path
import csv
import json
import sys
import math
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

def strict_read(path):
    def reject(value):
        raise ValueError("Non-standard JSON constant: " + value)
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=reject)

def main():
    audit = ROOT / "artifacts" / "audits"
    with (audit / "RCA-01.2B_policy_outcomes.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    groups = defaultdict(list)
    for row in rows:
        groups[row["baseline"]].append(row)
    stats = {}
    ids = {}
    for name, group in groups.items():
        ids[name] = {row["case_id"] for row in group}
        stats[name] = {
            "n": len(group),
            "stop": sum(row["seq_action"] == "STOP" for row in group),
            "raw_correct": sum(int(float(row["seq_raw_ac1_buggy"])) for row in group),
            "unconditional_correct": sum(int(float(row["seq_unconditional_ac1"])) for row in group),
            "fixed_correct": sum(int(float(row["fixed_tmax_ac1"])) for row in group),
            "pre_injection_stop": sum(row["seq_action"] == "STOP" and row["alert_status"] == "early_false_alarm" and float(row["det_minus_inject_sec"]) + float(row["seq_horizon_sec"]) < 0 for row in group),
            "semantic_mismatches": sum(float(row["seq_unconditional_ac1"]) != float(row["seq_action"] == "STOP" and row["seq_top1"] == row["root_cause_service"]) for row in group),
        }
    expected = {
        "nsigma": {"n":70,"stop":51,"raw_correct":31,"unconditional_correct":24,"fixed_correct":29,"pre_injection_stop":9,"semantic_mismatches":0},
        "robust_mad": {"n":70,"stop":56,"raw_correct":25,"unconditional_correct":20,"fixed_correct":22,"pre_injection_stop":12,"semantic_mismatches":0},
    }
    same_ids = ids.get("nsigma") == ids.get("robust_mad") and len(ids.get("nsigma", set())) == 70
    assert len(rows) == 140 and same_ids and stats == expected, (len(rows), same_ids, stats)
    strict_read(audit / "RCA-01.2B_evidence.json")
    try:
        strict_read(audit / "RCA-01.2_evidence.json")
        historical_strict = True
    except ValueError:
        historical_strict = False
    trace = strict_read(ROOT / "artifacts/traces/online_boutique_5763527ffb4f_trace.json")
    steps = trace["steps"]
    trace_stats = {
        "confidence": [s["calibrated_confidence"] for s in steps],
        "final_action": trace["final_action"],
        "cumulative_prefix_row_visits": sum(s["records_processed"] for s in steps),
        "final_prefix_rows": steps[-1]["records_processed"],
        "ranking_compute_sum_sec": sum(s["compute_time_sec"] for s in steps),
    }
    assert trace_stats["confidence"] == [0.2] * 5 and trace_stats["final_action"] == "ABSTAIN"
    assert trace_stats["cumulative_prefix_row_visits"] == 4775 and trace_stats["final_prefix_rows"] == 1151
    from src.data.rcaeval_adapter import extract_service_from_metric_col
    from src.baselines.ranking import _aggregate_service_scores
    mapping = {c: extract_service_from_metric_col(c) for c in ("svc_a_cpu", "svc_a_mem", "svc_b_cpu")}
    scores = _aggregate_service_scores({"svc_a_cpu": 99.0, "svc_a_mem": 50.0, "svc_b_cpu": 1.0}, ("svc_a", "svc_b"))
    print(json.dumps({"artifact_checks": "PASS", "rows": len(rows), "same_ids": same_ids, "policy": stats, "historical_json_strict": historical_strict, "trace": trace_stats, "mapping": mapping, "aggregate_scores": scores, "r06_zero_score_defect_reproduced": all(v == 0 for v in scores.values())}, indent=2, allow_nan=False))

if __name__ == "__main__":
    main()
