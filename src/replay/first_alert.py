"""Causal first-alert detector with explicit simulated availability clock.

No oracle metadata enters these functions. Scores are computed offline using
only trailing windows; first-alert replay is not an online resource benchmark.
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from src.data.rcaeval_adapter import IncidentRecord, extract_service_from_metric_col


def nonnegative(x,name):
    if type(x) not in (int,float) or not np.isfinite(x) or x<0:
        raise ValueError(f"Invalid {name}")
    return float(x)


@dataclass(frozen=True)
class Alert:
    event_time: float | None
    available_time: float | None
    observation_deadline: float | None
    opportunities: int
    evaluated_rows: int
    status: str


def score_stream(record: IncidentRecord, *, scale="std", metric_filter="service", delay=0.,
                 baseline_window=120, recent_window=5, min_baseline=60):
    """Return timestamps, per-row scores and eligible opportunity mask.

    Baseline and recent windows do not overlap. Invalid metric values are
    missing. Duplicate or unordered finite timestamps are refused. Column
    selection uses header semantics only; it does not infer counter type.
    """
    d=nonnegative(delay,"delay")
    for v in (baseline_window,recent_window,min_baseline):
        if type(v)!=int or v<1:
            raise ValueError("Invalid window")
    if min_baseline>baseline_window or min_baseline<2 or scale not in {"std","iqr"} or metric_filter not in {"service","all_non_total"}:
        raise ValueError("Invalid detector settings")
    if record.has_arrival_time:
        raise ValueError("This contract only supports simulated fixed delay")
    frame=record.telemetry
    t=pd.to_numeric(frame["event_time"],errors="coerce").to_numpy(dtype=float)
    finite=np.isfinite(t)
    t=t[finite]
    if len(t)>1 and not (np.diff(t)>0).all():
        raise ValueError("Require strictly increasing finite timestamps")
    available=t+d
    if not np.isfinite(available).all():
        raise ValueError("Invalid available timestamps")
    cols=[c for c in frame.columns if c!="event_time" and not c.lower().endswith("total") and "-total" not in c.lower()
          and (metric_filter=="all_non_total" or extract_service_from_metric_col(c) is not None)]
    if not cols or not len(t):
        return t,available,np.empty((len(t),0)),np.zeros(len(t),dtype=bool)
    x=frame.loc[finite,cols].apply(pd.to_numeric,errors="coerce").replace([np.inf,-np.inf],np.nan)
    past=x.rolling(baseline_window,min_periods=min_baseline)
    if scale=="std":
        center=past.mean().shift(recent_window)
        spread=past.std(ddof=0).shift(recent_window)
    else:
        center=past.median().shift(recent_window)
        spread=((past.quantile(.75)-past.quantile(.25))/1.349).shift(recent_window)
    recent=x.rolling(recent_window,min_periods=recent_window).median()
    center=center.to_numpy()
    spread=spread.to_numpy()
    denom=np.maximum(spread,np.maximum(1e-3,.05*np.abs(center)))
    with np.errstate(invalid="ignore",divide="ignore",over="ignore"):
        z=np.abs((recent.to_numpy()-center)/denom)
    z[~np.isfinite(z)]=np.nan
    return t,available,z,np.isfinite(z).any(axis=1)


def first_alert(stream, *, threshold, persistence, min_columns=2):
    threshold=nonnegative(threshold,"threshold")
    if threshold==0 or type(persistence)!=int or persistence<1 or type(min_columns)!=int or min_columns<1:
        raise ValueError("Invalid alert criterion")
    t,available,z,_=stream
    eligible=np.isfinite(z).sum(axis=1)>=min_columns
    hits=eligible & ((z>=threshold).sum(axis=1)>=min_columns)
    streak,opportunities=0,0
    for i,hit in enumerate(hits):
        opportunities+=int(eligible[i])
        streak=streak+1 if hit else 0
        if streak>=persistence:
            return Alert(float(t[i]),float(available[i]),float(available[i]),opportunities,i+1,"ALERT")
    return Alert(None,None,float(available[-1]) if len(t) else None,opportunities,len(t),"NO_ALERT")


def detect_first_alert(record, *, threshold=6.,persistence=3,min_columns=2,scale="std",
                       metric_filter="service",delay=0.,baseline_window=120,recent_window=5,min_baseline=60):
    return first_alert(score_stream(record,scale=scale,metric_filter=metric_filter,delay=delay,
        baseline_window=baseline_window,recent_window=recent_window,min_baseline=min_baseline),
        threshold=threshold,persistence=persistence,min_columns=min_columns)


def prefix_at(record,decision_time,delay=0.):
    """Same availability clock as detector; no second delay on decision_time."""
    d=nonnegative(delay,"delay")
    if type(decision_time) not in (int,float) or not np.isfinite(decision_time):
        raise ValueError("Invalid decision time")
    if record.has_arrival_time:
        raise ValueError("Fixed simulated delay only")
    t=pd.to_numeric(record.telemetry["event_time"],errors="coerce")
    return record.telemetry.loc[np.isfinite(t)&((t+d)<=decision_time)].copy()
