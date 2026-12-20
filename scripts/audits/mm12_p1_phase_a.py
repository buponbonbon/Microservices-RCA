"""Offline Phase A design and guards. No telemetry, network or fitting."""
import argparse
import json
from math import isfinite
from pathlib import Path
from collections import Counter, defaultdict
from itertools import combinations
from statistics import median

from scripts.audits.mm12_p1_preflight import (
    AUDIT, DATA, LOCK, ROOT, REV, canonical, lock_hash, oracle, pinned, require,
    sha, utc, validate, verify_source,
)

FOLDS = AUDIT / "MM12_P1_EXPLORATORY_FOLDS_V2.json"
SIZE = AUDIT / "MM12_P1_SIZE_AND_P4_SCREENING.json"
PROTOCOL_V2 = ROOT / "docs/research/MM12_P1_PROTOCOL_V2.md"
V2_SHA256 = "24df3d74bbee1a16cf63997f858f446e14384d72dd1f883bc02e8737def23072"
V21_SHA256 = "fba49155dbc8c16ed6ccf9130e074d0e1f1ec680850c01306ef4a5c4e1244678"
PARENT = "ada5d61d417f3a955d6e7ba479cc12f9d0dd2217"
SEED = 42
ROLES = ("outer_test", "inner_dev", "inner_cal")
FILES = ("alerts.parquet", "events.parquet", "logs.parquet", "metrics.parquet",
         "task.json", "topology.json", "traces.parquet")


def tie(items):
    return sha(canonical([SEED, sorted(items)]))


def time_stats(service, group_of):
    windows, trigger = {}, Counter()
    for task, gt in service.items():
        a, b = utc(gt["time_range_start"]), utc(gt["time_range_end"])
        require(a < b, "invalid interval")
        windows[task] = (a, b)
        event = gt["alert_trigger_time"]
        trigger["missing" if not event else "inside" if a <= utc(event) < b else "outside"] += 1
    lengths = [(b - a).total_seconds() for a, b in windows.values()]
    counts = Counter()
    involved = defaultdict(set)
    for t, u in combinations(windows, 2):
        a, b = windows[t]
        c, d = windows[u]
        gap = (max(a, c) - min(b, d)).total_seconds()
        key = ("overlap" if gap < 0 else "touch" if gap == 0 else
               "near_0_300s" if gap <= 300 else "300_600s" if gap <= 600 else
               "600_1800s" if gap <= 1800 else "over_1800s")
        counts[key] += 1
        involved[key].update((t, u))
        if group_of[t] != group_of[u]:
            counts["cross_group_" + key] += 1
    keys = ["overlap", "touch", "near_0_300s", "300_600s", "600_1800s", "over_1800s"]
    return {
        "alert_window": "UNVERIFIED", "clock": "GT time_range_start/end UTC [start,end)",
        "duration_s_min_median_max": [min(lengths), median(lengths), max(lengths)],
        "trigger": dict(trigger), "pairs": {
            key: {"count": counts[key], "cases": len(involved[key]),
                  "cross_group": counts["cross_group_" + key]} for key in keys},
    }


def build_folds(cache):
    data, lock = json.loads(DATA.read_bytes()), json.loads(LOCK.read_bytes())
    validate(data, lock)
    receipts, cases = verify_source(cache)
    require(receipts == data["files"], "preflight byte receipts differ")
    service = {t: g for t, g in cases.items() if oracle(g)[0] == "service"}
    require(sorted(service) == lock["distribution"]["service_ids"], "service cohort changed")
    exposed = set(pinned()["sample"]["task_ids"])
    pairs = defaultdict(list)
    for task, case in service.items():
        pairs[oracle(case)[1]].append(task)
    # No answer-key names in the public fold table.
    groups = {f"G{i:02d}": sorted(tasks)
              for i, tasks in enumerate(sorted(pairs.values(), key=tie), 1)}
    group_of = {t: g for g, ids in groups.items() for t in ids}
    unseen = {g for g, ids in groups.items() if exposed.isdisjoint(ids)}
    require(len(groups) == 24 and len(unseen) == 6, "unexpected group inventory")

    def size(gs):
        return sum(len(groups[g]) for g in gs)

    tests = [[g] for g in sorted(unseen, key=lambda g: (len(groups[g]), g))]
    for g in sorted(groups.keys() - unseen, key=lambda x: (-len(groups[x]), x)):
        i = min((i for i, x in enumerate(tests) if len(x) < 4),
                key=lambda i: (size(tests[i]), len(tests[i]), i))
        tests[i].append(g)

    def table(gs):
        tasks = sorted(t for g in gs for t in groups[g])
        return dict(group_ids=sorted(gs), task_ids=tasks, n_groups=len(gs), n_cases=len(tasks),
                    p0=len(exposed.intersection(tasks)), no_prior_telemetry=len(set(tasks) - exposed),
                    unexposed_cases=size(unseen.intersection(gs)),
                    unexposed_groups=len(unseen.intersection(gs)))

    folds = []
    use = Counter()
    for i, outer in enumerate(tests, 1):
        train = sorted(groups.keys() - set(outer))
        # One calibration split per outer fold. No optimization on model performance.
        options = (c for c in combinations(train, 5) if len(unseen.intersection(c)) == 1)
        cal = min(options, key=lambda c: (abs(4 * size(c) - size(train)),
                                          sum(use[g] ** 2 for g in c), tie(c)))
        use.update(cal)
        folds.append(dict(fold=i, outer_test=table(outer), inner_dev=table(set(train) - set(cal)),
                          inner_cal=table(cal)))
    return dict(base=PARENT, seed=SEED, scope="exploratory_grouped_pilot",
                independent_confirmation="HOLD_SAMPLE", phase_b_authorized=False,
                method="Outer grouped CV K=6, one inner dev/cal split per fold",
                provenance_lock_sha256=lock["sha256"], pair_key=["expected_fault_id", "target_service"],
                group_ids="Order by SHA256 of canonical [42, sorted task IDs], no GT names",
                p0_task_ids=sorted(exposed), groups=groups, cohort=table(groups),
                timing=time_stats(service, group_of), folds=folds)


def decision(*, common_k, relative_gain, random_delta, caller_delta, beats_metrics,
             ci_lower, ci_upper, p0_gain, other_gain):
    """Pure protocol predicate. Deltas are proportions, no model data required."""
    require(type(common_k) is int and 0 <= common_k <= 77, "invalid common coverage")
    if common_k < 9:  # (K - 1)/77 >= 0.10 first holds at K = 9
        return "HOLD_P1_COVERAGE"
    require(all(x is not None and isfinite(x) for x in (relative_gain, random_delta, caller_delta))
            and type(beats_metrics) is bool, "incomplete comparison")
    if (relative_gain < 0.10 or min(random_delta, caller_delta) < -0.03
            or not beats_metrics):
        return "NO_GO_ALGO_PIVOT_EMPIRICAL"
    if (any(x is None or not isfinite(x) for x in (ci_lower, ci_upper, p0_gain, other_gain))
            or ci_lower <= 0 or ci_upper < ci_lower or p0_gain * other_gain < 0):
        return "HOLD_P1_UNCERTAIN"
    return "EXPLORATORY_PASS_REVIEW_FOR_P2"


def matched_severity(n_spans, random_count, structured_count):
    """C1 accepts only matched counts on one shared clean case/window."""
    return (all(type(x) is int for x in (n_spans, random_count, structured_count))
            and n_spans > 0 and random_count == structured_count
            and 35 * n_spans <= 100 * structured_count <= 45 * n_spans)


def report_label(machine_label):
    if machine_label in {"HOLD_P1_UNCERTAIN", "HOLD_P1_COVERAGE"}:
        return "INCONCLUSIVE_LIMITED_EVIDENCE"
    return machine_label


def inventory(files, ids):
    """Fail closed unless all seven members have explicit GitLab payload metadata."""
    expected = {f"RCA100/cases/{t}/{n}" for t in ids for n in FILES}
    if set(files) != expected or len(expected) != 539:
        return {"status": "SIZE_UNVERIFIED"}
    by_file, by_task = Counter(), Counter()
    pointers = external = lfs = 0
    for path, row in files.items():
        raw, blob = row.get("rawSize"), row.get("size")
        if type(raw) is not int or type(blob) is not int or min(raw, blob) <= 0:
            return {"status": "SIZE_UNVERIFIED"}
        if row.get("externalStorage") == "lfs" and row.get("storedExternally") is True:
            if raw <= blob:
                return {"status": "SIZE_UNVERIFIED"}
            lfs += 1
            pointers += blob
            external += raw
        elif (row.get("externalStorage") is not None or row.get("storedExternally")
              or blob != raw or path.endswith(".parquet")):
            return {"status": "SIZE_UNVERIFIED"}
        _, _, task, name = path.split("/")
        by_file[name] += raw
        by_task[task] += raw
    total = sum(by_file.values())
    reserve = (total + 1) // 2
    return dict(status="VERIFIED", files=len(files), lfs_files=lfs, pointer_bytes_excluded=pointers,
                lfs_payload_bytes=external, file_bytes=dict(by_file), task_bytes=dict(by_task),
                raw_telemetry_bytes=total, reserve_factor=0.50, reserve_bytes=reserve,
                planned_disk_bytes=total + reserve, disk_limit_bytes=5_000_000_000,
                headroom_bytes=5_000_000_000 - total - reserve,
                disk_blocker=total + reserve > 5_000_000_000)


def verify_design(design):
    require(lock_hash(design) == design["sha256"] and design["base"] == PARENT, "fold digest")
    require(design["independent_confirmation"] == "HOLD_SAMPLE"
            and design["phase_b_authorized"] is False, "research boundary")
    lock = json.loads(LOCK.read_bytes())
    validate(json.loads(DATA.read_bytes()), lock)
    require(lock["sha256"] == design["provenance_lock_sha256"], "preflight lock mismatch")
    groups = design["groups"]
    exposed = set(pinned()["sample"]["task_ids"])
    require(exposed == set(design["p0_task_ids"]), "P0 exposure")
    unseen = {g for g, tasks in groups.items() if exposed.isdisjoint(tasks)}
    require(len(groups) == 24 and len(unseen) == 6, "pair count")
    require(sorted(t for ts in groups.values() for t in ts) == lock["distribution"]["service_ids"],
            "wrong cohort")

    def check_table(row, count):
        gs = set(row["group_ids"])
        require(len(gs) == len(row["group_ids"]) == count == row["n_groups"], "role size")
        tasks = sorted(t for g in gs for t in groups[g])
        require(row["task_ids"] == tasks and len(tasks) == row["n_cases"], "role tasks")
        require(row["p0"] == len(exposed.intersection(tasks))
                and row["no_prior_telemetry"] == len(set(tasks) - exposed)
                and row["unexposed_groups"] == len(gs & unseen)
                and row["unexposed_cases"] == sum(len(groups[g]) for g in gs & unseen),
                "exposure counts")
        return gs

    check_table(design["cohort"], 24)
    oof = []
    require([f["fold"] for f in design["folds"]] == list(range(1, 7)), "fold count")
    for fold in design["folds"]:
        split = [check_table(fold[k], n) for k, n in zip(ROLES, (4, 15, 5))]
        require(all(a.isdisjoint(b) for a, b in combinations(split, 2)), "pair leakage")
        oof.extend(split[0])
    require(sorted(oof) == sorted(groups), "OOF duplication")


def verify_screen(screen, design):
    require(screen["sha256"] == lock_hash(screen) and screen["commit"] == REV
            and screen["base"] == PARENT, "screen digest")
    require(screen["folds_sha256"] == design["sha256"]
            and screen["protocol_version"] == "V2.1"
            and screen["protocol_v2_sha256"] == V2_SHA256
            and screen["protocol_sha256"] == sha(PROTOCOL_V2.read_bytes()) == V21_SHA256,
            "design pin")
    result = inventory(screen["files"], design["cohort"]["task_ids"])
    require(result == screen["inventory"] and result["status"] == screen["status"] == "VERIFIED",
            "unverified sizes")
    require(sum(result["task_bytes"][t] for t in design["p0_task_ids"]) == pinned()["telemetry_bytes"],
            "P0 byte total")
    p4 = screen["p4_screen"]
    require(len(p4["archive_bytes"]) == 18 and sum(p4["archive_bytes"].values())
            == p4["total_compressed_bytes"] and not p4["activation"], "external screen")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    design = json.loads(FOLDS.read_bytes())
    verify_design(design)
    verify_screen(json.loads(SIZE.read_bytes()), design)
    if args.verify_cache:
        require(canonical(build_folds(args.verify_cache)) ==
                canonical({k: v for k, v in design.items() if k != "sha256"}), "fold replay")
        print("PASS: cached GT pair membership and deterministic fold replay")
    print("PASS: six outer folds, 539 payload sizes, protocol digest. HOLD_SAMPLE. Phase B closed.")


if __name__ == "__main__":
    main()
