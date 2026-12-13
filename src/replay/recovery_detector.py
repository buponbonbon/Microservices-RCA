"""Bounded CUSUM-inspired recovery candidates; oracle-free features."""
import numpy as np
import pandas as pd
from src.data.rcaeval_adapter import extract_service_from_metric_col
from src.replay.first_alert import Alert, nonnegative

def residual_stream(record, reference="rolling", delay=0.):
    d=nonnegative(delay,"delay")
    if reference not in {"rolling","fixed"} or record.has_arrival_time:
        raise ValueError("Invalid reference or availability contract")
    f=record.telemetry
    t=pd.to_numeric(f["event_time"],errors="coerce").to_numpy(dtype=float)
    finite=np.isfinite(t); t=t[finite]
    if len(t)>1 and not (np.diff(t)>0).all(): raise ValueError("Unordered or duplicate timestamps")
    if not np.isfinite(t+d).all(): raise ValueError("Invalid availability")
    cols=[c for c in f.columns if extract_service_from_metric_col(c) is not None and "-total" not in c.lower() and not c.lower().endswith("total")]
    x=f.loc[finite,cols].apply(pd.to_numeric,errors="coerce").replace([np.inf,-np.inf],np.nan)
    if not len(t) or not cols: return t,t+d,np.empty((len(t),0))
    recent=x.rolling(5,min_periods=5).median().to_numpy()
    if reference=="rolling":
        past=x.rolling(120,min_periods=60)
        center=past.mean().shift(5).to_numpy()
        spread=past.std(ddof=0).shift(5).to_numpy()
    else:
        # Use first 120 observed rows, never any oracle-selected normal interval.
        # No score until five entirely subsequent rows are available.
        if len(t)<125: return t,t+d,np.full(recent.shape,np.nan)
        warm=x.iloc[:120]
        center=warm.mean().where(warm.count()>=60).to_numpy()
        spread=warm.std(ddof=0).where(warm.count()>=60).to_numpy()
    with np.errstate(invalid="ignore",divide="ignore",over="ignore"):
        z=(recent-center)/np.maximum(spread,np.maximum(.001,.05*np.abs(center)))
    if reference=="fixed": z[:124]=np.nan
    z[~np.isfinite(z)]=np.nan
    return t,t+d,z

def cusum_first_alert(stream, *, k, h, min_columns):
    k,h=nonnegative(k,"k"),nonnegative(h,"h")
    if not k or not h or type(min_columns)!=int or min_columns<1:
        raise ValueError("Invalid CUSUM settings")
    t,available,z=stream
    if z.ndim!=2 or len(t)!=len(available) or len(t)!=len(z):
        raise ValueError("Inconsistent stream")
    up=np.zeros(z.shape[1]); down=np.zeros_like(up)
    opportunities=0
    for i,row in enumerate(z):
        valid=np.isfinite(row)
        up=np.where(valid,np.maximum(0.,up+row-k),0.)
        down=np.where(valid,np.maximum(0.,down-row-k),0.)
        eligible=valid.sum()>=min_columns
        opportunities+=int(eligible)
        if eligible and (valid & ((up>=h)|(down>=h))).sum()>=min_columns:
            return Alert(float(t[i]),float(available[i]),float(available[i]),opportunities,i+1,"ALERT")
    return Alert(None,None,float(available[-1]) if len(t) else None,opportunities,len(t),"NO_ALERT")

def detect_recovery(record, *, reference, k, h, min_columns, delay=0.):
    return cusum_first_alert(residual_stream(record,reference,delay),k=k,h=h,min_columns=min_columns)
