import json
from pathlib import Path

import pytest

from scripts.audits import mm12_p0_audit as audit


def test_offline(monkeypatch):
    original = Path.open

    def guard(path, *args, **kwargs):
        assert path == audit.MANIFEST
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guard)
    audit.main()


@pytest.mark.parametrize("source", ["logs", "directory", "task.json", "../RE3"])
def test_oracle_source(source):
    doc = json.loads(audit.MANIFEST.read_bytes())
    doc["sources"]["RCA100 v1.1"]["label_source"] = source
    with pytest.raises(ValueError):
        audit.validate_manifest(doc)


@pytest.mark.parametrize("label", ["UNKNOWN", "SEPARATED", "UNSEPARATED"])
def test_decision(label):
    row = dict(collector_vs_outage_label=label, cases_checked=18)
    for state in ["HOLD_EVIDENCE", "INELIGIBLE", "BLOCKED_ACCESS"]:
        audit.validate_decision(dict(row, status=state))
    row["status"] = "ELIGIBLE_FOR_PILOT"
    with pytest.raises(ValueError):
        audit.validate_decision(row)
    audit.validate_decision(dict(row, pilot_scope="controlled_missingness_pilot"))
    if label != "SEPARATED":
        with pytest.raises(ValueError):
            audit.validate_decision(dict(row, pilot_scope="natural"))


def test_pointer():
    assert audit.is_lfs_pointer(b"version https://git-lfs.github.com/spec/v1\r\noid sha256:abc")
    assert not audit.is_lfs_pointer(b"PAR1")


def test_missing_not_zero():
    doc = json.loads(audit.MANIFEST.read_bytes())
    doc["sources"]["RCA100 v1.1"]["cases"]["t066"]["caller_requests"] = 0
    with pytest.raises(ValueError):
        audit.validate_manifest(doc)
