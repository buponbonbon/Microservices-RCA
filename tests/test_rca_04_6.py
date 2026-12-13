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
