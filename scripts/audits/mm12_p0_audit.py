"""Verify recovered MM12 P0 observations offline. Never open raw or held-out data."""
import hashlib
import json
from pathlib import Path
from statistics import mean, median

MANIFEST = Path(__file__).resolve().parents[2] / "artifacts/audits/MM12_P0_MANIFEST.json"
SAMPLE_SHA = "60b72deb32359f26a49a2bc5010c0182c83f01a0968603cc56308d2334dcc636"


def is_lfs_pointer(data):
    return data.removeprefix(b"\xef\xbb\xbf").lstrip().partition(b"\n")[0].strip() == (
        b"version https://git-lfs.github.com/spec/v1"
    )


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def validate_decision(row):
    status = row["status"]
    require(status in {"HOLD_EVIDENCE", "BLOCKED_ACCESS", "INELIGIBLE", "ELIGIBLE_FOR_PILOT"},
            "unknown status")
    label = row["collector_vs_outage_label"]
    require(label in {"UNKNOWN", "SEPARATED", "UNSEPARATED"}, "unknown label")
    if status == "ELIGIBLE_FOR_PILOT":
        require(row.get("pilot_scope") and row["cases_checked"] > 0, "missing scope or evidence")
        if label != "SEPARATED":
            require(row["pilot_scope"] == "controlled_missingness_pilot", "unsupported scope")
    else:
        require("pilot_scope" not in row, "scope without eligibility")


def summarize(rows, root_counts):
    n = len(rows)
    require(n == sum(root_counts) > 0 and min(root_counts) > 0, "invalid class counts")
    groups = [r["group"] for r in rows]
    chance = mean(1 / r["candidates"] for r in rows)
    reference = mean(1 / g for g in groups)
    unique = groups.count(1) / n
    coverage = dict(none=0, partial=0, full=0)
    for row in rows:
        count = row["trace_bins"]
        coverage["none" if not count else "partial" if count < row["window_bins"] else "full"] += 1
    return dict(N=n, coverage=coverage, caller_cases=sum(r["caller"] == "USABLE" for r in rows),
                sibling_cases=sum(r["sibling"] == "USABLE" for r in rows),
                caller_requests=sum(r["caller_requests"] for r in rows if r["caller"] == "USABLE"),
                unique_mask_fraction=unique, group_min_median_max=[min(groups), median(groups), max(groups)],
                mean_random_chance=chance, majority_class_rate=max(root_counts) / n,
                oracle_mask_tie_reference=reference, tie_over_random=reference / chance,
                DIAGNOSTIC_FLAG=unique >= 0.5 or reference / chance >= 2)


def validate_manifest(doc):
    require(doc["audit"] == "MM12-P0-AUDIT", "wrong audit")
    sources = doc["sources"]
    require(set(sources) == {"AnoMod", "RCA100 v1.1"}, "unexpected source")
    for row in sources.values():
        validate_decision(row)
    require(sources["AnoMod"]["status"] == "HOLD_EVIDENCE", "AnoMod oracle unresolved")
    r = sources["RCA100 v1.1"]
    require(r["label_source"] == "answer_key/*.gt.json", "invalid oracle")
    require(r["oracle_counts"] == dict(service=77, pod=0, node=15, multi_level=0, unspecified=11),
            "oracle counts")
    ids = r["sample"]["task_ids"]
    require(r["sample"]["seed"] == 42 and hashlib.sha256(" ".join(ids).encode()).hexdigest()
            == SAMPLE_SHA, "sample changed")
    require(set(r["cases"]) == set(ids) and r["cases_checked"] == len(ids), "missing cases")
    for row in r["cases"].values():
        require(0 <= row["trace_bins"] <= row["any_service_trace_bins"] <= row["window_bins"]
                and 1 <= row["group"] <= row["candidates"] == 19, "invalid bins or group")
        for key, count in (("caller", "caller_requests"), ("sibling", "paired_callers")):
            value = row[count]
            require((row[key] == "NOT_EVALUABLE" and value is None)
                    or (row[key] == "USABLE" and type(value) is int and value > 0), "invalid count")
        require(row["sibling"] != "USABLE" or row["caller"] == "USABLE", "missing caller")
    summary = summarize(list(r["cases"].values()), r["root_counts"])
    require(summary == r["summary"], "summary mismatch")
    return summary


def main():
    data = MANIFEST.read_bytes()
    require(not is_lfs_pointer(data), "LFS pointer")
    print(json.dumps(validate_manifest(json.loads(data)), indent=2))


if __name__ == "__main__":
    main()
