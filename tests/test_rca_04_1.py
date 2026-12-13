import numpy as np
import pandas as pd
import pytest
from dataclasses import replace
from src.data.rcaeval_adapter import IncidentRecord
from src.replay.recovery_detector import detect_recovery,cusum_first_alert,residual_stream
from src.replay.first_alert import prefix_at

def rec(anomaly=True):
    t=np.arange(250,dtype=float)
    x=np.ones(len(t))
    if anomaly: x[160:]=20.
    return IncidentRecord("synthetic","ob",pd.DataFrame({"event_time":t,"a_cpu":x,"b_mem":x.copy()}),("a","b"))

@pytest.mark.parametrize("reference",["rolling","fixed"])
def test_positive_delay_prefix_mutation(reference):
    r=rec(); cfg={"reference":reference,"k":1.,"h":12.,"min_columns":2}
    a=detect_recovery(r,**cfg)
    assert a.status=="ALERT" and a.event_time>=160
    d=detect_recovery(r,delay=3.,**cfg)
    assert d.event_time==a.event_time and d.available_time==a.event_time+3
    p=prefix_at(r,d.available_time,3.)
    assert detect_recovery(replace(r,telemetry=p),**cfg)==a
    assert detect_recovery(replace(r,telemetry=p.iloc[:-1]),**cfg).status=="NO_ALERT"
    f=r.telemetry.copy(); f.loc[f.event_time>a.event_time,["a_cpu","b_mem"]]=-1e9
    assert detect_recovery(replace(r,telemetry=f),**cfg)==a

@pytest.mark.parametrize("reference",["rolling","fixed"])
def test_constant_no_alert(reference):
    r=rec(False); a=detect_recovery(r,reference=reference,k=1.,h=12.,min_columns=2)
    assert a.status=="NO_ALERT" and a.observation_deadline==249

def test_accumulate_and_missing_reset():
    t=np.arange(6,dtype=float); z=np.array([[3.],[3.],[np.nan],[3.],[3.],[3.]])
    a=cusum_first_alert((t,t,z),k=1.,h=6.,min_columns=1)
    assert a.event_time==5 and a.opportunities==5
    assert cusum_first_alert((t,t,z),k=1.,h=6.,min_columns=2).status=="NO_ALERT"

def test_negative_shift():
    t=np.arange(3,dtype=float); z=np.array([[-3.],[-3.],[-3.]])
    assert cusum_first_alert((t,t,z),k=1.,h=6.,min_columns=1).event_time==2

def test_fixed_warmup_and_errors():
    r=rec()
    t,_,z=residual_stream(r,"fixed")
    assert np.isnan(z[:124]).all() and np.isfinite(z[124:]).all()
    with pytest.raises(ValueError): residual_stream(r,"bad")
    with pytest.raises(ValueError): residual_stream(r,"fixed",float("nan"))
