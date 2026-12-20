"""Only the fixed preflight receipts, protocol, recovered P0 manifest and synthetic inputs."""
import json
from itertools import combinations
from pathlib import Path

import pytest

from scripts.audits import mm12_p1_preflight as audit


def documents():
    return json.loads(audit.DATA.read_bytes()), json.loads(audit.LOCK.read_bytes())


def test_offline_and_hold(monkeypatch):
    original = Path.open
    opened = set()

    def guard(path, mode="r", *args, **kwargs):
        assert mode == "rb"
        assert path in {audit.DATA, audit.LOCK, audit.PROTOCOL, audit.P0}
        opened.add(path)
        return original(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guard)
    data, lock = documents()
    audit.validate(data, lock)
    assert len(opened) == 4
    assert len(data["files"]) == 107
    assert lock["status"] == "HOLD_SAMPLE" and not lock["executable"]
    assert all(not v for v in lock["partitions"].values())
    assert set(lock["p0_reservations"]) == set(audit.pinned()["sample"]["task_ids"])
    assert len(lock["p0_reservations"]) == 18
    assert set(lock["p0_reservations"].values()) == {"P1_dev"}
    assert set(lock["p0_reservations"]).isdisjoint(lock["partitions"]["P4_confirm"])


def example():
    ids = list(audit.pinned()["sample"]["task_ids"]) + ["a", "b", "c", "d"]
    parts = dict(zip(audit.PARTS, [ids[:18], ["a"], ["b"], ["c", "d"]]))
    groups = {t: "group-" + t for t in ids}
    groups["d"] = groups["c"]
    return parts, groups, ids, ids[:18]


@pytest.mark.parametrize("left,right", list(combinations(audit.PARTS, 2)))
def test_pairwise_case_and_group_leakage(left, right):
    parts, groups, ids, exposed = example()
    audit.check_split(parts, groups, ids, exposed)
    task = parts[left][0]
    parts[right].append(task)
    with pytest.raises(ValueError, match="case overlap"):
        audit.check_split(parts, groups, ids, exposed)
    parts[right].pop()
    groups[parts[right][0]] = groups[task]
    with pytest.raises(ValueError, match="group overlap"):
        audit.check_split(parts, groups, ids, exposed)


@pytest.mark.parametrize("dest", ["P1_eval", "P4_confirm"])
def test_exposure(dest):
    parts, groups, ids, exposed = example()
    parts[dest].append(parts["P1_dev"].pop())
    with pytest.raises(ValueError, match="exposure leak"):
        audit.check_split(parts, groups, ids, exposed)


def test_empty_is_not_a_split():
    parts, groups, ids, exposed = example()
    with pytest.raises(ValueError, match="empty"):
        audit.check_split(dict.fromkeys(parts, []), groups, ids, exposed)


@pytest.mark.parametrize("change", ["file", "lock", "protocol", "activate"])
def test_tampering(change):
    data, lock = documents()
    if change == "file":
        data["files"]["answer_key/t001.gt.json"]["sha256"] = "a" * 64
    elif change == "lock":
        lock["seed"] = 0
    else:
        if change == "protocol":
            lock["protocol_sha256"] = "0" * 64
        else:
            lock["executable"] = True
        lock["sha256"] = audit.lock_hash(lock)
    with pytest.raises(ValueError):
        audit.validate(data, lock)


@pytest.mark.parametrize("folder,name", [
    ("/tmp/mm12p1.test", "../Mendes/61"), ("/tmp/mm12p1.test", "cases/t001/task.json"),
    ("/tmp/mm12p1.test", "RCAEval/RE3"), ("/Mendes/test/81", "manifest.txt"),
    ("/RCAEval/validation", "answer_key/t001.gt.json"), ("/RCAEval/test", "manifest.txt"),
])
def test_forbidden_paths(monkeypatch, folder, name):
    monkeypatch.setattr(Path, "open", lambda *a, **k: pytest.fail("unexpected file access"))
    with pytest.raises(ValueError, match="unexpected path"):
        audit.read_payload(Path(folder), name)


def test_pointer_rejected(monkeypatch):
    from io import BytesIO
    monkeypatch.setattr(Path, "open", lambda *a: BytesIO(b"version https://git-lfs.github.com/spec/v1\n"))
    with pytest.raises(ValueError, match="pointer"):
        audit.read_payload(Path("/tmp/mm12p1.fixture"), "manifest.txt")
