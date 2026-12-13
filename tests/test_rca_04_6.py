import hashlib
import json
import zipfile
import numpy as np
import pandas as pd
import pytest
from dataclasses import replace
from src.data.rcaeval_adapter import IncidentRecord,anonymize_case_id
from src.evaluation.matched_deadline import rank_at,BACKENDS,ARMS,DEADLINES
from scripts.audits import run_rca_04_6_confirmation as runner

def test_explicit_baro_mapping():
    t=np.arange(241,dtype=float)
    r=IncidentRecord("s","train_ticket",pd.DataFrame({"event_time":t,"a_cpu":np.sin(t)}),("a",))
    def fake(frame,inject_time,dataset,dk_select_useful):
        assert dataset=="re1-tt" and frame.time.max()==200.
        assert not dk_select_useful
        return {"scores":{"a_cpu":5.}}
    assert rank_at(r,170.,200.,"baro_upstream",fake)["top"]=="a"
    assert rank_at(replace(r,system_id="unknown"),170.,200.,"baro_upstream",fake)["error"].startswith("KeyError")

def test_frozen_id_and_variant(tmp_path):
    p=tmp_path/"data.zip"
    with zipfile.ZipFile(p,"w") as z:
        for name in ("data.csv","simple_data.csv","inject_time.txt"):
            z.writestr("RE1-TT/ts-order_cpu/1/"+name,"test")
    cid=anonymize_case_id("ts-order_cpu_1","train_ticket","RE1-TT")
    h=hashlib.sha256((cid+"\n").encode()).hexdigest()
    with zipfile.ZipFile(p) as z:
        assert list(runner.inventory(z,expected=1,ids_sha=h))==[cid]
        with pytest.raises(ValueError): runner.inventory(z,expected=1,ids_sha="wrong")

def fixture_rows(pattern):
    rows=[]
    for i in range(125):
        for d in runner.DETECTORS:
            for backend in BACKENDS:
                for deadline in DEADLINES:
                    for arm in ARMS:
                        ok=pattern(i,backend,arm)
                        rows.append({"case_id":str(i),"system":"train_ticket","scenario":str(i//5),"family":"cpu",
                            "detector":d,"backend":backend,"deadline":deadline,"arm":arm,"status":"CORRECT" if ok else "WRONG"})
    return rows

def test_aggregate_positive_and_complete():
    rows=fixture_rows(lambda i,b,arm: arm=="O" or i%5==0)
    e=runner.aggregate(rows)
    assert e["ledger_rows"]==11250 and e["positive_replication_screen"]
    assert e["cross_system_decision"]=="POSITIVE_GAP_REPLICATION_SCREEN"
    assert e["primary"]["nsigma"]["clusters"]==25
    assert e["primary"]["nsigma"]["ci98_333"]==pytest.approx([.8,.8])
    with pytest.raises(ValueError): runner.aggregate(rows[:-1])
    with pytest.raises(ValueError): runner.aggregate(rows[:-1]+[rows[0]])

def test_direction_and_small_effect():
    rows=fixture_rows(lambda i,b,arm: arm=="A" or i%5==0)
    e=runner.aggregate(rows)
    assert e["magnitude_screen"] and not e["positive_replication_screen"]
    assert e["cross_system_decision"]=="MAGNITUDE_SCREEN_ONLY_DIRECTION_DIFFERS"
    e=runner.aggregate(fixture_rows(lambda i,b,arm:i%2==0))
    assert not e["magnitude_screen"] and e["cross_system_decision"]=="SMALL_EFFECT_EVIDENCE_SCREEN_NOT_MET"

def test_censor_bounds_and_unmatched():
    a=[{"case_id":str(i),"system":"train_ticket","scenario":str(i//5),"status":"CORRECT"} for i in range(25)]
    b=[dict(x,status="CENSORED") for x in a]
    e=runner.primary_contrast(a,b)
    assert e["delta"]==1 and e["censor_bounds"]==[0,1]
    with pytest.raises(ValueError):runner.primary_contrast(a,b[:-1])


def test_cli_exports_complete_ledger(tmp_path,monkeypatch):
    from src.data.rcaeval_adapter import IncidentOracle,IncidentBundle
    def acquire(key,dest):
        assert key=="tt"
        with zipfile.ZipFile(dest,"w"): pass
        return {"sha256":runner.ARCHIVE_SHA}
    monkeypatch.setattr(runner,"acquire",acquire)
    monkeypatch.setattr(runner,"inventory",lambda z:{str(i):None for i in range(125)})
    monkeypatch.setattr(runner,"load_baro",lambda *a:object())
    monkeypatch.setattr(runner,"synthetic_upstream_check",lambda *a:[{"pass":True}])
    monkeypatch.setattr(runner,"checks_for",lambda *a:[{"pass":True}])
    def load_one(z,entry,cid,stage):
        t=np.arange(401,dtype=float)
        r=IncidentRecord(cid,"train_ticket",pd.DataFrame({"event_time":t,"a_cpu":np.sin(t)}),("a",))
        o=IncidentOracle(cid,"train_ticket","cpu","a",200.)
        return IncidentBundle(r,o)
    monkeypatch.setattr(runner,"load_one",load_one)
    monkeypatch.setattr(runner,"detect",lambda r,d:210.)
    monkeypatch.setattr(runner,"evaluate_case",lambda r,o,alert,b,baro:[
        {"deadline":d,"arm":a,"status":"CORRECT" if a=="O" else "WRONG"}
        for d in DEADLINES for a in ARMS])
    out=tmp_path/"output"
    assert runner.main(["--upstream",str(tmp_path),"--output",str(out)])==0
    e=json.loads((out/"RCA-04.6_evidence.json").read_text())
    assert e["ledger_rows"]==11250 and e["tt_cases_evaluated"]==125
    assert e["original_ob_ss_test_cases_evaluated"]==0 and e["scientific_gate"]=="HOLD"
    assert len((out/"RCA-04.6_partial_ledger.jsonl").read_text().splitlines())==11250
