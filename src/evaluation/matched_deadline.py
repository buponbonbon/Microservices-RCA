"""Matched-deadline audit. Oracle only in controlled reference arms/scoring."""
from __future__ import annotations
import hashlib
import importlib.util
import sys
from pathlib import Path
import numpy as np
from src.baselines.ranking import NSigmaBaseline, RobustMADBaseline
from src.data.rcaeval_adapter import extract_service_from_metric_col
from src.replay.first_alert import prefix_at

UPSTREAM="3c3e25f3f50a511beb777117b63ead4acb8fdf5a"
BLOBS={"RCAEval/e2e/baro.py":"5244266f605aea4e48711867d0c047cd9927ce58",
       "RCAEval/io/time_series.py":"13a432b86506821d82fdf1634ad197b48ec1442a"}
ARMS=("H","O","G","A","P")
DEADLINES=(30,60,120)
BACKENDS=("nsigma","robust_mad","baro_upstream")
BARO_DATASETS={"online_boutique":"re1-ob","sock_shop":"re1-ss","train_ticket":"re1-tt"}
HISTORY=120.
WAIT=30.


def load_baro(checkout):
    checkout=Path(checkout).resolve()
    for path,expected in BLOBS.items():
        data=(checkout/path).read_bytes()
        digest=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        if digest!=expected: raise ValueError("Upstream blob mismatch: "+path)
    sys.path.insert(0,str(checkout))
    spec=importlib.util.spec_from_file_location("pinned_baro",checkout/"RCAEval/e2e/baro.py")
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.baro


def rank_at(record,anchor,cutoff,backend,baro=None):
    if not np.isfinite(anchor) or not np.isfinite(cutoff) or anchor>cutoff:
        raise ValueError("Invalid anchor/cutoff")
    prefix=prefix_at(record,float(cutoff))
    prefix=prefix.loc[prefix.event_time>=anchor-HISTORY].copy()
    candidates=set(record.candidate_services)
    columns=[c for c in prefix if c!="event_time" and extract_service_from_metric_col(c) in candidates]
    prefix=prefix[["event_time",*columns]]
    if len(prefix.loc[prefix.event_time<anchor])<5 or not (prefix.event_time>=anchor).any() or not columns:
        return {"top":None,"rows":len(prefix),"error":None}
    prefix[columns]=prefix[columns].replace([np.inf,-np.inf],np.nan).ffill().fillna(0.)
    try:
        if backend=="baro_upstream":
            if baro is None: raise ValueError("Missing pinned upstream")
            out=baro(prefix.rename(columns={"event_time":"time"}),inject_time=anchor,
                     dataset=BARO_DATASETS[record.system_id],
                     dk_select_useful=False)
            scores={}
            for col,v in out["scores"].items():
                service=extract_service_from_metric_col(col)
                if service in candidates and np.isfinite(v):
                    scores[service]=max(scores.get(service,0.),float(v))
        elif backend in ("nsigma","robust_mad"):
            method=NSigmaBaseline() if backend=="nsigma" else RobustMADBaseline()
            scores=method.rank(prefix,record.candidate_services,anchor).service_scores
        else: raise ValueError("Unknown backend")
        order=sorted(scores,key=lambda x:(-scores[x],x))
        top=order[0] if order and scores[order[0]]>0 and (len(order)==1 or scores[order[0]]>scores[order[1]]) else None
        return {"top":top,"rows":len(prefix),"error":None}
    except Exception as exc:
        return {"top":None,"rows":len(prefix),"error":type(exc).__name__+": "+str(exc)[:180]}


def evaluate_case(record,oracle,alert,backend,baro=None):
    """P schedule generated without oracle; retrospective classification only."""
    end=float(record.telemetry.event_time.max())
    inj=float(oracle.fault_injection_time)
    cache={}
    def ranked(anchor,cutoff):
        key=(anchor,cutoff)
        if key not in cache: cache[key]=rank_at(record,anchor,cutoff,backend,baro)
        return cache[key]
    def outcome(arm,d,status=None,anchor=None,decision=None):
        out={"arm":arm,"deadline":d,"anchor_delta":None if anchor is None else anchor-inj,
             "decision_delta":None if decision is None else decision-inj,"status":status,
             "top":None,"rows":0,"error":None}
        if status is None:
            r=ranked(anchor,decision)
            out.update(r)
            out["status"]="EXECUTION_FAILURE" if r["error"] else "ABSTAIN" if r["top"] is None else (
                "PRE_INJECTION_COMMIT" if arm=="P" and decision<inj else
                "CORRECT" if r["top"]==oracle.root_cause_service else "WRONG")
        return out
    schedule=None if alert is None else alert+WAIT
    results=[]
    for d in DEADLINES:
        cutoff=inj+d
        complete=end>=cutoff
        gated=alert is not None and alert<=cutoff
        results.append(outcome("H",d,anchor=inj,decision=end) if end>=inj else outcome("H",d,"CENSORED"))
        results.append(outcome("O",d,anchor=inj,decision=cutoff) if complete else outcome("O",d,"CENSORED"))
        for arm,anchor in (("G",inj),("A",alert)):
            if not gated:
                results.append(outcome(arm,d,"NO_ALERT_BY_DEADLINE" if complete else "CENSORED"))
            elif not complete:
                results.append(outcome(arm,d,"CENSORED"))
            else: results.append(outcome(arm,d,anchor=anchor,decision=cutoff))
        if not gated:
            results.append(outcome("P",d,"NO_ALERT_BY_DEADLINE" if complete else "CENSORED"))
        elif schedule>cutoff:
            results.append(outcome("P",d,"SCHEDULE_LATE",anchor=alert,decision=schedule))
        elif schedule>end:
            results.append(outcome("P",d,"CENSORED",anchor=alert,decision=schedule))
        else: results.append(outcome("P",d,anchor=alert,decision=schedule))
    return results


def summarize(rows):
    from collections import Counter
    n=len(rows); c=Counter(r["status"] for r in rows)
    correct=c["CORRECT"]; commits=correct+c["WRONG"]
    return {"n":n,"counts":dict(sorted(c.items())),"success_lower":correct/n,
            "success_upper":(correct+c["CENSORED"])/n,"coverage":commits/n,
            "conditional_accuracy":correct/commits if commits else None,
            "premature_commits":c["PRE_INJECTION_COMMIT"]}


def paired(a,b,seed=43,reps=1000):
    """Descriptive cluster bootstrap, paired on exact IDs and stratified by system."""
    aa={r["case_id"]:r for r in a}; bb={r["case_id"]:r for r in b}
    if len(aa)!=len(a) or len(bb)!=len(b) or aa.keys()!=bb.keys() or not aa:
        raise ValueError("Unmatched cohort")
    groups={}
    for cid,x in aa.items():
        y=bb[cid]
        if (x["system"],x["scenario"])!=(y["system"],y["scenario"]):
            raise ValueError("Mismatched scenario")
        diff=int(x["status"]=="CORRECT")-int(y["status"]=="CORRECT")
        groups.setdefault(x["system"],{}).setdefault(x["scenario"],[]).append(diff)
    rng=np.random.default_rng(seed)
    total=np.zeros(reps); size=np.zeros(reps)
    for system,clusters in sorted(groups.items()):
        arrays=list(clusters.values())
        sums=np.array([sum(x) for x in arrays]); counts=np.array([len(x) for x in arrays])
        draws=rng.integers(0,len(arrays),size=(reps,len(arrays)))
        total+=sums[draws].sum(axis=1); size+=counts[draws].sum(axis=1)
    sa,sb=summarize(a),summarize(b)
    return {"delta_lower":sa["success_lower"]-sb["success_lower"],
            "censor_sensitivity":[sa["success_lower"]-sb["success_upper"],sa["success_upper"]-sb["success_lower"]],
            "descriptive_ci95":np.quantile(total/size,[.025,.975]).tolist(),
            "n":len(a),"scenario_clusters":sum(len(x) for x in groups.values())}
