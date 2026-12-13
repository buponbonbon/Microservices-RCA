"""Development-only diagnostics and bounded recovery; no new test evaluation."""
import argparse
from collections import defaultdict,Counter
from dataclasses import asdict,replace
import hashlib
import json
from pathlib import Path
import tempfile
import numpy as np
import pandas as pd
from scripts.audits.run_rca_04_development import (
    ROOT,SPLIT,load_dev,record_result,summarize,feasible,
)
from src.data.rcaeval_adapter import extract_service_from_metric_col
from src.replay.first_alert import score_stream,first_alert,prefix_at
from src.replay.recovery_detector import residual_stream,cusum_first_alert,detect_recovery

CANDIDATES={}
for ref in ("rolling","fixed"):
    for k,h,m in ((1.,12.,2),(1.5,20.,2),(1.5,20.,1)):
        CANDIDATES[f"{ref}-{k:g}-{h:g}-{m}"]={"reference":ref,"k":k,"h":h,"min_columns":m}


def finite_stats(x):
    x=np.asarray(x,dtype=float); x=x[np.isfinite(x)]
    if not len(x): return None
    return {"n":int(len(x)),"median":float(np.median(x)),"std":float(np.std(x)),
            "iqr":float(np.percentile(x,75)-np.percentile(x,25)),"p95":float(np.percentile(x,95))}


def diagnostic(b):
    rec=b.record
    t,_,z,_=score_stream(rec,scale="std",metric_filter="service")
    alert=first_alert((t,t,z,np.isfinite(z).any(axis=1)),threshold=6,persistence=3)
    inj=b.oracle.fault_injection_time
    pre=t<inj; post=(t>=inj)&(t<=inj+120)
    cols=[c for c in rec.telemetry.columns if extract_service_from_metric_col(c) is not None and "-total" not in c.lower() and not c.lower().endswith("total")]
    frame=rec.telemetry.loc[np.isfinite(rec.telemetry.event_time),cols]
    x=frame.to_numpy(dtype=float)
    rows=[]
    for j,col in enumerate(cols):
        p,q=finite_stats(x[pre,j]),finite_stats(x[post,j])
        zp,zq=finite_stats(z[pre,j]),finite_stats(z[post,j])
        hit_pre=z[pre,j]; hit_post=z[post,j]
        def exceed(a):
            a=a[np.isfinite(a)]
            return float((a>=6).mean()) if len(a) else None
        triggered=False
        if alert.event_time is not None:
            idx=int(np.searchsorted(t,alert.event_time))
            triggered=bool(z[idx,j]>=6)
        rows.append({"suffix":col.rpartition("_")[2],"metric":col,
                     "pre":p,"post120":q,"pre_score":zp,"post_score":zq,
                     "pre_missing":1-(p["n"] if p else 0)/int(pre.sum()) if pre.any() else None,
                     "post_missing":1-(q["n"] if q else 0)/int(post.sum()) if post.any() else None,
                     "pre_exceed":exceed(hit_pre),"post_exceed":exceed(hit_post),
                     "standardized_median_shift":abs(q["median"]-p["median"])/max(p["std"],.001,.05*abs(p["median"])) if p and q else None,
                     "confirmation_hit":triggered})
    return record_result(b,alert.available_time,alert.opportunities,alert.evaluated_rows,alert.observation_deadline),rows


def aggregate(profiles):
    groups=defaultdict(list)
    for case,metrics in profiles:
        for m in metrics:
            groups[(case["system"],case["family"],m["suffix"])].append((case,m))
    out=[]
    for (system,family,suffix),items in sorted(groups.items()):
        def stats(fn):
            return finite_stats([v for c,m in items if (v:=fn(m)) is not None])
        out.append({"system":system,"family":family,"suffix":suffix,"metric_instances":len(items),
                    "incident_count":len({c["case_id"] for c,m in items}),
                    "early_confirmation_hits":sum(c["category"]=="early" and m["confirmation_hit"] for c,m in items),
                    "early_confirmation_incidents":len({c["case_id"] for c,m in items if c["category"]=="early" and m["confirmation_hit"]}),
                    "pre_std":stats(lambda m:m["pre"]["std"] if m["pre"] else None),
                    "pre_iqr":stats(lambda m:m["pre"]["iqr"] if m["pre"] else None),
                    "pre_missing":stats(lambda m:m["pre_missing"]),
                    "post_missing":stats(lambda m:m["post_missing"]),
                    "pre_exceed":stats(lambda m:m["pre_exceed"]),
                    "post_exceed":stats(lambda m:m["post_exceed"]),
                    "pre_score_p95":stats(lambda m:m["pre_score"]["p95"] if m["pre_score"] else None),
                    "post_score_p95":stats(lambda m:m["post_score"]["p95"] if m["post_score"] else None),
                    "standardized_median_shift":stats(lambda m:m["standardized_median_shift"])})
    return out


def evaluate(bundles,candidates):
    rows={k:[] for k in candidates}
    for i,b in enumerate(bundles):
        cache={}
        for name,cfg in candidates.items():
            ref=cfg["reference"]
            if ref not in cache: cache[ref]=residual_stream(b.record,ref)
            a=cusum_first_alert(cache[ref],k=cfg["k"],h=cfg["h"],min_columns=cfg["min_columns"])
            rows[name].append(record_result(b,a.available_time,a.opportunities,a.evaluated_rows,a.observation_deadline))
        if (i+1)%25==0: print(f"Recovery scored {i+1}/{len(bundles)}",flush=True)
    return rows


def check_invariance(bundles,cfg):
    checks=[]
    for system in sorted({b.record.system_id for b in bundles}):
        for b in [b for b in bundles if b.record.system_id==system][:2]:
            r=b.record
            a=detect_recovery(r,**cfg); d=detect_recovery(r,delay=3.,**cfg)
            cut=a.event_time if a.event_time is not None else float(r.telemetry.event_time.iloc[len(r.telemetry)//2])
            truncated=replace(r,telemetry=prefix_at(r,cut+3,3.))
            m=r.telemetry.copy(); m.loc[m.event_time>cut,[c for c in m if c!="event_time"]]=999999.
            t=detect_recovery(truncated,**cfg); f=detect_recovery(replace(r,telemetry=m),**cfg)
            checks.append({"case_id":r.case_id,"prefix":t.event_time==a.event_time,
                "mutation":f.event_time==a.event_time if a.event_time is not None else f.event_time is None or f.event_time>cut,
                "delay":d.event_time==a.event_time and (d.available_time==a.event_time+3 if a.event_time is not None else d.available_time is None)})
    return checks


def main():
    p=argparse.ArgumentParser(); p.add_argument("--output-dir",type=Path,required=True); a=p.parse_args()
    a.output_dir.mkdir(parents=True,exist_ok=False)
    manifest=json.loads(SPLIT.read_text())
    with tempfile.TemporaryDirectory() as stage:
        train,val=load_dev(ROOT/"data/raw/rcaeval",manifest,Path(stage))
        profiles={}
        for part,bundles in (("train",train),("validation",val)):
            profiles[part]=[diagnostic(b) for b in bundles]
        baseline_counts={"train":{"early":36,"exact":0,"timely":94,"late":3,"missed":17},
                         "validation":{"early":13,"exact":0,"timely":27,"late":1,"missed":9}}
        reproduced={part:summarize([c for c,m in rows]) for part,rows in profiles.items()}
        assert all(reproduced[k]["overall"]["counts"]==v for k,v in baseline_counts.items()),"RCA-04 selected detector did not reproduce"
        grouped={part:aggregate(rows) for part,rows in profiles.items()}
        # Legacy counts pinned from exact original artifact; no recomputation or retuning.
        legacy={"train":{"overall":{"early_rate":91/150,"timely_rate":56/150}},
                "validation":{"overall":{"early_rate":32/50,"timely_rate":18/50}}}
        train_rows=evaluate(train,CANDIDATES)
        sums={k:summarize(v) for k,v in train_rows.items()}
        ok=[k for k,s in sums.items() if feasible(s,legacy["train"])]
        def key(k):
            s=sums[k]["overall"]; med=s["median_timely_delay"]
            return (-s["timely_rate"],s["early_rate"],float("inf") if med is None else med,k)
        best=min(ok or list(CANDIDATES),key=key)
        freeze={"selected":best,"config":CANDIDATES[best],"train_feasible":ok,"split_sha256":hashlib.sha256(SPLIT.read_bytes()).hexdigest()}
        (a.output_dir/"frozen_recovery.json").write_text(json.dumps(freeze,indent=2,allow_nan=False))
        val_rows=evaluate(val,{best:CANDIDATES[best]}) if ok else {}
        val_sums={k:summarize(v) for k,v in val_rows.items()}
        validation_pass=bool(ok) and feasible(val_sums[best],legacy["validation"])
        checks=check_invariance(train,CANDIDATES[best])
        if ok: checks+=check_invariance(val,CANDIDATES[best])
    invariance=all(c["prefix"] and c["mutation"] and c["delay"] for c in checks)
    result={"schema_version":1,"scientific_gate":"HOLD","engineering_screen":"PASS" if validation_pass and invariance else "HOLD",
            "original_reproduced":reproduced,"train":sums,"validation":val_sums,"freeze":freeze,
            "validation_screen_pass":validation_pass,"invariance_pass":invariance,"checks":checks,
            "test_cases_evaluated":0,"diagnostic_cases":200,"recovery_train_cases":150,
            "recovery_validation_cases":50 if ok else 0,"validation_is_reused_development":True}
    for filename,data in (("RCA-04.1_evidence.json",result),("RCA-04.1_metric_profiles.json",grouped),
                          ("RCA-04.1_incidents.json",{"train":train_rows,"validation":val_rows})):
        (a.output_dir/filename).write_text(json.dumps(data,indent=2,allow_nan=False))
    print(json.dumps({"screen":result["engineering_screen"],"freeze":freeze,"invariance":invariance,
        "train_by_system":{k:{s:v["counts"] for s,v in row["by_system"].items()} for k,row in sums.items()},
        "validation_by_system":{k:{s:v["counts"] for s,v in row["by_system"].items()} for k,row in val_sums.items()},
        "test_cases_evaluated":0},indent=2,allow_nan=False))
    return 0 if invariance else 1

if __name__=="__main__": raise SystemExit(main())
