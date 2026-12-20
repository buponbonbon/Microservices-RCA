"""Offline checks on committed metadata and synthetic boundary values only."""
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

import pytest

from scripts.audits import mm12_p1_phase_a as phase
from scripts.audits.mm12_p1_preflight import PROTOCOL, P0


def design():
    return json.loads(phase.FOLDS.read_bytes())


def screen():
    return json.loads(phase.SIZE.read_bytes())


def test_checks_are_offline_and_read_only(monkeypatch):
    allowed = {phase.FOLDS, phase.SIZE, phase.DATA, phase.LOCK, phase.PROTOCOL_V2, PROTOCOL, P0}
    original = Path.open
    seen = set()

    def guarded(path, mode="r", *args, **kwargs):
        assert mode == "rb" and path in allowed
        seen.add(path)
        return original(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guarded)
    d = design()
    phase.verify_design(d)
    phase.verify_screen(screen(), d)
    assert seen == allowed


def test_roles_and_oof():
    d = design()
    groups = d["groups"]
    all_tasks = set(d["cohort"]["task_ids"])
    assert len(all_tasks) == 77
    oof = Counter()
    for fold in d["folds"]:
        rows = [fold[role] for role in phase.ROLES]
        assert [len(r["group_ids"]) for r in rows] == [4, 15, 5]
        assert [r["p0"] for r in rows] == [3, 11, 4]
        assert [r["unexposed_groups"] for r in rows] == [1, 4, 1]
        for left, right in combinations(rows, 2):
            assert set(left["group_ids"]).isdisjoint(right["group_ids"])
            assert set(left["task_ids"]).isdisjoint(right["task_ids"])
        for row in rows:
            assert sorted(t for g in row["group_ids"] for t in groups[g]) == row["task_ids"]
        assert {t for r in rows for t in r["task_ids"]} == all_tasks
        oof.update(rows[0]["task_ids"])
    assert oof == Counter(all_tasks)
    for field, total in (("p0", 18), ("no_prior_telemetry", 59), ("unexposed_cases", 11)):
        assert sum(f["outer_test"][field] for f in d["folds"]) == total


def test_rehashed_leak_rejected():
    d = design()
    fold = d["folds"][0]
    fold["inner_cal"]["group_ids"][0] = fold["inner_dev"]["group_ids"][0]
    d["sha256"] = phase.lock_hash(d)
    with pytest.raises(ValueError):
        phase.verify_design(d)


@pytest.mark.parametrize("part", ["fold", "size", "protocol"])
def test_digest_change(part):
    d, s = design(), screen()
    if part == "fold":
        d["seed"] += 1
    elif part == "size":
        s["files"][next(iter(s["files"]))]["rawSize"] += 1
    else:
        s["protocol_sha256"] = "0" * 64
        s["sha256"] = phase.lock_hash(s)
    with pytest.raises(ValueError):
        phase.verify_design(d)
        phase.verify_screen(s, d)


def test_time_proxy_and_gap_boundaries():
    timing = design()["timing"]
    assert timing["alert_window"] == "UNVERIFIED"
    assert sum(g["count"] for g in timing["pairs"].values()) == 77 * 76 // 2
    assert timing["pairs"]["overlap"] == dict(count=52, cases=36, cross_group=0)
    assert timing["pairs"]["near_0_300s"]["count"] == 0


@pytest.mark.parametrize("problem", ["pointer", "missing_size", "missing_file", "wrong_flag"])
def test_unreliable_size_has_no_budget_claim(problem):
    files = screen()["files"]
    path = next(k for k in files if k.endswith("traces.parquet"))
    if problem == "pointer":
        files[path]["rawSize"] = files[path]["size"]
    elif problem == "missing_size":
        del files[path]["rawSize"]
    elif problem == "missing_file":
        del files[path]
    else:
        files[path]["storedExternally"] = False
    assert phase.inventory(files, design()["cohort"]["task_ids"]) == {"status": "SIZE_UNVERIFIED"}


def test_payload_budget():
    s = screen()
    result = phase.inventory(s["files"], design()["cohort"]["task_ids"])
    assert result == s["inventory"]
    assert result["lfs_files"] == 385 and result["files"] == 539
    assert result["raw_telemetry_bytes"] == 2739054905
    assert result["planned_disk_bytes"] == 4108582358
    assert result["disk_blocker"] is False
    next(iter(s["files"].values()))["rawSize"] += 1000000000
    assert phase.inventory(s["files"], design()["cohort"]["task_ids"])["disk_blocker"]


@pytest.mark.parametrize(("changes", "expected"), [
    (dict(common_k=0, relative_gain=None, ci_lower=None), "HOLD_P1_COVERAGE"),
    (dict(common_k=8, beats_metrics=False, random_delta=-0.2), "HOLD_P1_COVERAGE"),
    (dict(relative_gain=0.0999, ci_lower=0), "NO_GO_ALGO_PIVOT_EMPIRICAL"),
    (dict(random_delta=-0.03001), "NO_GO_ALGO_PIVOT_EMPIRICAL"),
    (dict(caller_delta=-0.03001, p0_gain=-0.2), "NO_GO_ALGO_PIVOT_EMPIRICAL"),
    (dict(beats_metrics=False, ci_lower=None), "NO_GO_ALGO_PIVOT_EMPIRICAL"),
    (dict(ci_lower=0), "HOLD_P1_UNCERTAIN"),
    (dict(ci_lower=-0.01), "HOLD_P1_UNCERTAIN"),
    (dict(ci_lower=None), "HOLD_P1_UNCERTAIN"),
    (dict(other_gain=None), "HOLD_P1_UNCERTAIN"),
    (dict(p0_gain=-0.01), "HOLD_P1_UNCERTAIN"),
    (dict(), "EXPLORATORY_PASS_REVIEW_FOR_P2"),
])
def test_decision_priority(changes, expected):
    inputs = dict(common_k=9, relative_gain=0.10, random_delta=-0.03, caller_delta=-0.03,
                  beats_metrics=True, ci_lower=0.01, ci_upper=0.2, p0_gain=0.02, other_gain=0.03)
    assert phase.decision(**(inputs | changes)) == expected
