import numpy as np
import pandas as pd
import pytest
from dataclasses import replace
from src.data.rcaeval_adapter import IncidentRecord
from src.replay.first_alert import detect_first_alert, prefix_at, score_stream, first_alert

def record(n=180,anomaly=100):
    t=np.arange(n,dtype=float)
    x=np.ones(n)
    if anomaly is not None: x[anomaly:]=20.
    return IncidentRecord("synthetic","ob",pd.DataFrame({"event_time":t,"a_cpu":x,"b_mem":x.copy()}),("a","b"))

CFG={"baseline_window":60,"min_baseline":30,"recent_window":3,"threshold":5.,"persistence":3}

@pytest.mark.parametrize("scale",["std","iqr"])
def test_confirmation_and_delay(scale):
    rec=record()
    a=detect_first_alert(rec,scale=scale,**CFG)
    # Trailing median of [1,20,20] first crosses at 101; three hits: 101,102,103.
    t,_,z,_=score_stream(rec,scale=scale,baseline_window=60,min_baseline=30,recent_window=3)
    hits=(z>=5.).sum(axis=1)>=2
    assert not hits[t<101].any()
    assert hits[(t>=101)&(t<=103)].tolist()==[True,True,True]
    assert a.status=="ALERT" and a.event_time==103.
    b=detect_first_alert(rec,scale=scale,delay=3.,**CFG)
    assert b.event_time==a.event_time and b.available_time==a.event_time+3.
    prefix=prefix_at(rec,b.available_time,3.)
    assert prefix.event_time.max()==a.event_time
    assert detect_first_alert(replace(rec,telemetry=prefix),scale=scale,delay=3.,**CFG)==b
    assert detect_first_alert(replace(rec,telemetry=prefix.iloc[:-1]),scale=scale,**CFG).status=="NO_ALERT"

@pytest.mark.parametrize("scale",["std","iqr"])
def test_mutation_invariance(scale):
    r=record(); a=detect_first_alert(r,scale=scale,**CFG)
    changed=r.telemetry.copy()
    changed.loc[changed.event_time>a.event_time,["a_cpu","b_mem"]]=1e9
    assert detect_first_alert(replace(r,telemetry=changed),scale=scale,**CFG)==a

@pytest.mark.parametrize("n",[0,10,180])
def test_no_alert(n):
    r=record(n,None); a=detect_first_alert(r,**CFG)
    assert a.status=="NO_ALERT" and a.event_time is None and a.available_time is None
    assert a.observation_deadline==(float(n-1) if n else None)

def test_nonfinite_metrics_and_timestamps():
    r=record()
    df=r.telemetry.copy(); df.loc[3,"event_time"]=np.nan; df.loc[7,"a_cpu"]=np.inf
    a=detect_first_alert(replace(r,telemetry=df),**CFG)
    assert a.event_time==103.
    assert len(prefix_at(replace(r,telemetry=df),50.))==50

def test_refuses_invalid_order_and_delay():
    r=record()
    df=r.telemetry.copy(); df.loc[3,"event_time"]=2.
    with pytest.raises(ValueError): detect_first_alert(replace(r,telemetry=df),**CFG)
    with pytest.raises(ValueError): detect_first_alert(r,delay=float("nan"),**CFG)
    with pytest.raises(ValueError): prefix_at(r,30.,-1.)
    with pytest.raises(ValueError): detect_first_alert(replace(r,has_arrival_time=True),**CFG)

def test_filter_is_header_based():
    r=record(); df=r.telemetry.copy()
    df["host_node-memory-active-bytes"]=df["a_cpu"]
    df["a_container-cpu-seconds-total"]=df["a_cpu"]
    r=replace(r,telemetry=df)
    assert score_stream(r,metric_filter="service")[2].shape[1]==2
    assert score_stream(r,metric_filter="all_non_total")[2].shape[1]==3

def test_no_evidence_resets_streak():
    t=np.arange(6,dtype=float)
    z=np.array([[6,6],[6,6],[np.nan,np.nan],[6,6],[6,6],[6,6]])
    a=first_alert((t,t,z,np.isfinite(z).any(axis=1)),threshold=5.,persistence=3)
    assert a.event_time==5 and a.opportunities==5 and a.evaluated_rows==6
