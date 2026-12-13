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
