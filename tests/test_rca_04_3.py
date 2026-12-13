import numpy as np
import pandas as pd
import pytest
from dataclasses import replace
from src.data.rcaeval_adapter import IncidentRecord,IncidentOracle
from src.evaluation.matched_deadline import evaluate_case,rank_at,summarize,paired

def record(end=350):
    t=np.arange(end+1,dtype=float)
    x=1.+.1*np.sin(t)
    x[t>=200]+=10
    y=1.+.1*np.cos(t)
    r=IncidentRecord("x","online_boutique",pd.DataFrame({"event_time":t,"a_cpu":x,"b_mem":y}),("a","b"))
    return r,IncidentOracle("x","online_boutique","cpu","a",200.)

def get(rows,arm,d=120):
    return next(r for r in rows if r["arm"]==arm and r["deadline"]==d)

def test_no_alert_and_shared_oracle():
    r,o=record()
    rows=evaluate_case(r,o,None,"nsigma")
    assert get(rows,"O")["status"]=="CORRECT"
    assert get(rows,"G")["status"]=="NO_ALERT_BY_DEADLINE"
    assert get(rows,"P")["status"]=="NO_ALERT_BY_DEADLINE"

def test_schedule_and_oracle_isolation():
    r,o=record()
    rows=evaluate_case(r,o,205.,"nsigma")
    assert get(rows,"P",30)["status"]=="SCHEDULE_LATE"
    assert get(rows,"P",120)["decision_delta"]==35
    moved=evaluate_case(r,replace(o,fault_injection_time=210.),205.,"nsigma")
    assert get(moved,"P",120)["decision_delta"]==25
    assert get(rows,"P")["top"]==get(moved,"P")["top"]
    assert get(rows,"P")["rows"]==get(moved,"P")["rows"]

def test_censor_and_known_schedule():
    r,o=record(250)
    a=evaluate_case(r,o,205.,"nsigma")
    assert get(a,"O")["status"]=="CENSORED"
    assert get(a,"P")["status"]=="CORRECT"
    assert get(evaluate_case(r,o,None,"nsigma"),"P")["status"]=="CENSORED"

def test_prefix_invariance():
    r,o=record()
    v=rank_at(r,200.,230.,"robust_mad")
    m=r.telemetry.copy(); m.loc[m.event_time>230,["a_cpu","b_mem"]]=1e9
    assert rank_at(replace(r,telemetry=m),200.,230.,"robust_mad")==v

def test_premature_commit():
    r,o=record()
    m=r.telemetry.copy(); m.loc[m.event_time>=100,"a_cpu"]+=100.
    a=evaluate_case(replace(r,telemetry=m),o,100.,"nsigma")
    assert get(a,"P")["status"]=="PRE_INJECTION_COMMIT"

def test_denominator_and_cluster_pair():
    a=[{"case_id":str(i),"system":"ob","scenario":"g"+str(i//2),"status":s}
       for i,s in enumerate(["CORRECT","NO_ALERT_BY_DEADLINE","CENSORED","PRE_INJECTION_COMMIT"])]
    s=summarize(a)
    assert s["success_lower"]==.25 and s["success_upper"]==.5 and s["conditional_accuracy"]==1
    assert summarize(a[1:])["conditional_accuracy"] is None
    p=paired(a,list(reversed(a)))
    assert p["delta_lower"]==0 and p["scenario_clusters"]==2
    with pytest.raises(ValueError): paired(a,a[:-1])

def test_upstream_prefix_adapter():
    r,o=record()
    calls=[]
    def fake(frame,inject_time,dataset,dk_select_useful):
        assert frame.time.max()==230 and frame.time.min()==80
        assert inject_time==200 and dataset=="re1-ob" and not dk_select_useful
        calls.append(1)
        return {"scores":{"a_cpu":5.,"b_mem":2.}}
    assert rank_at(r,200.,230.,"baro_upstream",fake)["top"]=="a"
    assert len(calls)==1


def test_main_exports_complete_ledger_and_evidence(tmp_path, monkeypatch):
    """Exercise CLI, loops, aggregate analysis and actual JSON writes without RE1."""
    import json
    from types import SimpleNamespace
    from scripts.audits import run_rca_04_3_matched_deadline as runner
    from src.evaluation import matched_deadline as engine

    # Match the historical detector-category integrity guard with synthetic IDs.
    parts = {"train": [], "validation": []}
    alerts = {}
    profiles = {
        ("train", "legacy"): [91, 0, 56, 0, 3],
        ("train", "std"): [36, 0, 94, 3, 17],
        ("validation", "legacy"): [32, 0, 18, 0, 0],
        ("validation", "std"): [13, 0, 27, 1, 9],
    }
    for part, n in (("train", 150), ("validation", 50)):
        for i in range(n):
            r, o = record()
            cid = f"{part}-{i}"
            system = "online_boutique" if i < n//2 else "sock_shop"
            r = replace(r, case_id=cid, system_id=system)
            o = replace(o, case_id=cid, system_id=system)
            parts[part].append(SimpleNamespace(record=r, oracle=o, load_audit=None))
        for detector in runner.DETECTORS:
            times = [v for v, count in zip((100.,200.,210.,330.,None),profiles[part,detector]) for _ in range(count)]
            for b, alert in zip(parts[part],times):
                alerts[b.record.case_id,detector] = alert

    split = tmp_path/"split.json"
    split.write_text("{}")
    monkeypatch.setattr(runner,"SPLIT",split)
    monkeypatch.setattr(runner,"load_dev",lambda *a: (parts["train"],parts["validation"]))
    monkeypatch.setattr(runner,"load_baro",lambda *a: object())
    monkeypatch.setattr(runner,"detect",lambda r,d: alerts[r.case_id,d])
    def fake_rank(record,anchor,cutoff,backend,baro):
        return {"top":"a","rows":int((record.telemetry.event_time<=cutoff).sum()),"error":None}
    monkeypatch.setattr(runner,"rank_at",fake_rank)
    monkeypatch.setattr(engine,"rank_at",fake_rank)
    out = tmp_path/"export"
    assert runner.main(["--upstream",str(tmp_path),"--output-dir",str(out)]) == 0
    evidence = json.loads((out/"RCA-04.3_evidence.json").read_text())
    ledger = json.loads((out/"RCA-04.3_incidents.json").read_text())
    assert evidence["ledger_rows"] == len(ledger) == 18000
    assert evidence["scientific_gate"] == "HOLD"
    assert evidence["test_cases_evaluated"] == 0
    assert evidence["execution_failure_rows"] == 0
