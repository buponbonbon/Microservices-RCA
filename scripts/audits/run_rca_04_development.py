"""Frozen RCA-04 development-only detector ablation. No test telemetry read."""
from dataclasses import asdict,replace
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import tempfile
import time
import numpy as np
from src.data.rcaeval_adapter import (
    load_rcaeval_suite, infer_system_id, _case_names, anonymize_case_id,
    scenario_key,
)
from src.replay.causal_gate import detect_causal_alert_onset
from src.replay.first_alert import score_stream, first_alert, detect_first_alert, prefix_at

ROOT=Path(__file__).resolve().parents[2]
SPLIT=ROOT/"artifacts/manifests/RCA-05_RE1_grouped_split_v1.json"
CANDIDATES={
    f"{scale}-{filter_}-{z}-{p}":{"scale":scale,"metric_filter":filter_,"threshold":z,"persistence":p}
    for scale,filter_,z,p in [
        ("std","all_non_total",6,3),("std","all_non_total",8,5),
        ("std","service",6,3),("std","service",8,5),("std","service",10,8),
        ("iqr","service",6,3),("iqr","service",8,5),
    ]
}
EARLY_MAX=.25
TIMELY_MIN=.5
TIMELY_WINDOW=120.


def load_dev(raw,manifest,stage):
    parts={k:set(manifest["splits"][k]["case_ids"]) for k in ("train","val","test")}
    if [len(parts[k]) for k in ("train","val","test")]!=[150,50,50] or any(parts[a]&parts[b] for a,b in (("train","val"),("train","test"),("val","test"))):
        raise ValueError("Invalid frozen split")
    dev=parts["train"]|parts["val"]
    found=set()
    bundles=[]
    for suite in ("RE1-OB","RE1-SS"):
        src=raw/suite; dst=stage/suite
        dirs=sorted({p.parent for filename in ("data.csv","simple_data.csv","inject_time.txt") for p in src.rglob(filename) if p.is_file()})
        for case in dirs:
            name,_=_case_names(case)
            cid=anonymize_case_id(name,infer_system_id(suite),suite)
            if cid not in dev:
                if cid not in parts["test"]:
                    raise ValueError("Unknown incident in archive inventory")
                continue
            if cid in found: raise ValueError("Duplicate development incident")
            found.add(cid)
            dest=dst/case.relative_to(src)
            dest.mkdir(parents=True,exist_ok=True)
            for name in ("data.csv","simple_data.csv","inject_time.txt"):
                if (case/name).is_file(): shutil.copy2(case/name,dest/name)
        loaded,failed=load_rcaeval_suite(dst,suite)
        if failed: raise ValueError(f"Development loader failures: {failed}")
        bundles.extend(loaded)
    if found!=dev or {b.record.case_id for b in bundles}!=dev or len(bundles)!=200:
        raise ValueError("Incomplete development cohort")
    train=[b for b in bundles if b.record.case_id in parts["train"]]
    val=[b for b in bundles if b.record.case_id in parts["val"]]
    if {scenario_key(b) for b in train}&{scenario_key(b) for b in val}:
        raise ValueError("Scenario overlap")
    return sorted(train,key=lambda b:b.record.case_id),sorted(val,key=lambda b:b.record.case_id)


def record_result(b,alert,opportunities=None,evaluated_rows=None,deadline=None):
    injection=b.oracle.fault_injection_time
    delay=None if alert is None else float(alert-injection)
    kind="missed" if delay is None else "early" if delay<0 else "exact" if delay==0 else "timely" if delay<=TIMELY_WINDOW else "late"
    t=b.record.telemetry["event_time"].to_numpy()
    end=float(t[-1])
    observed_end=end if alert is None else alert
    # Exposure rows are observed up to first alert or end, not detector eligible rows.
    observed=t[t<=observed_end]
    return {"case_id":b.record.case_id,"system":b.record.system_id,"family":b.oracle.fault_family,
            "alert_time":alert,"injection_relative_delay":delay,"category":kind,
            "observation_deadline":deadline if deadline is not None else observed_end,
            "stream_end":end,"opportunities":opportunities,"evaluated_rows":evaluated_rows,
            "observed_rows":int(len(observed)),"observed_pre_injection_rows":int((observed<injection).sum()),
            "observed_at_injection_rows":int((observed==injection).sum()),
            "observed_exposure_sec":float(observed[-1]-observed[0]) if len(observed) else 0.}


def evaluate(bundles,candidates):
    results={k:[] for k in ["legacy",*candidates]}
    for i,b in enumerate(bundles):
        legacy=detect_causal_alert_onset(b.record,min_baseline_points=120,z_threshold=6.,
            min_anomalous_cols=2,consecutive_steps=1,baseline_window=120,recent_window=5,exclude_cumulative=True)
        results["legacy"].append(record_result(b,legacy))
        cache={}
        for name,config in candidates.items():
            key=(config["scale"],config["metric_filter"])
            if key not in cache:
                cache[key]=score_stream(b.record,scale=key[0],metric_filter=key[1])
            alert=first_alert(cache[key],threshold=config["threshold"],persistence=config["persistence"])
            results[name].append(record_result(b,alert.available_time,alert.opportunities,alert.evaluated_rows,alert.observation_deadline))
        if (i+1)%25==0: print(f"Scored {i+1}/{len(bundles)} development incidents",flush=True)
    return results


def summary(rows):
    n=len(rows)
    counts={k:sum(r["category"]==k for r in rows) for k in ("early","exact","timely","late","missed")}
    timely=counts["exact"]+counts["timely"]
    delays=[r["injection_relative_delay"] for r in rows if r["category"] in ("exact","timely","late")]
    timely_delays=[r["injection_relative_delay"] for r in rows if r["category"] in ("exact","timely")]
    return {"n":n,"counts":counts,"early_rate":counts["early"]/n,"timely_rate":timely/n,
            "missed_rate":counts["missed"]/n,"post_or_at_injection_delays":{
                "n":len(delays),"median":float(np.median(delays)) if delays else None,
                "p95":float(np.percentile(delays,95)) if delays else None},
            "median_timely_delay":float(np.median(timely_delays)) if timely_delays else None,
            "observed_rows":sum(r["observed_rows"] for r in rows),
            "observed_pre_injection_rows":sum(r["observed_pre_injection_rows"] for r in rows),
            "observed_at_injection_rows":sum(r["observed_at_injection_rows"] for r in rows),
            "observed_exposure_sec":sum(r["observed_exposure_sec"] for r in rows),
            "opportunities":sum(r["opportunities"] for r in rows) if all(r["opportunities"] is not None for r in rows) else None}


def summarize(rows):
    return {"overall":summary(rows),
            "by_system":{v:summary([r for r in rows if r["system"]==v]) for v in sorted({r["system"] for r in rows})},
            "by_family":{v:summary([r for r in rows if r["family"]==v]) for v in sorted({r["family"] for r in rows})},
            "by_system_family":{f"{s}/{f}":summary([r for r in rows if (r["system"],r["family"])==(s,f)]) for s,f in sorted({(r["system"],r["family"]) for r in rows})}}


def feasible(s,baseline):
    return (all(v["early_rate"]<=EARLY_MAX and v["timely_rate"]>=TIMELY_MIN for v in s["by_system"].values())
            and s["overall"]["early_rate"]<baseline["overall"]["early_rate"]
            and s["overall"]["timely_rate"]>=baseline["overall"]["timely_rate"])


def pick(summaries):
    ok=[k for k in CANDIDATES if feasible(summaries[k],summaries["legacy"])]
    pool=ok or list(CANDIDATES)
    def order(k):
        s=summaries[k]["overall"]; med=s["median_timely_delay"]
        return (-s["timely_rate"],s["early_rate"],float("inf") if med is None else med,k)
    return min(pool,key=order),ok


def invariance(bundles,config):
    checks=[]
    # Fixed choice: first two canonical development IDs per system, no outcome filtering.
    for system in sorted({b.record.system_id for b in bundles}):
        for b in [b for b in bundles if b.record.system_id==system][:2]:
            rec=b.record
            alert=detect_first_alert(rec,**config)
            delayed=detect_first_alert(rec,delay=3.,**config)
            cut=alert.event_time if alert.event_time is not None else float(rec.telemetry["event_time"].iloc[len(rec.telemetry)//2])
            truncated=replace(rec,telemetry=prefix_at(rec,cut+3.,3.))
            changed=rec.telemetry.copy()
            future=changed["event_time"]>cut
            cols=[c for c in changed.columns if c!="event_time"]
            changed.loc[future,cols]=999999.
            mutated=detect_first_alert(replace(rec,telemetry=changed),**config)
            trunc_alert=detect_first_alert(truncated,**config)
            expected=alert.event_time
            prefix_ok=trunc_alert.event_time==expected if expected is not None else trunc_alert.event_time is None
            mutation_ok=mutated.event_time==expected if expected is not None else mutated.event_time is None or mutated.event_time>cut
            delay_ok=delayed.event_time==expected and (delayed.available_time==expected+3 if expected is not None else delayed.available_time is None)
            checks.append({"case_id":rec.case_id,"system":system,"original_alert":expected,
                           "prefix_invariant":prefix_ok,"future_mutation_invariant":mutation_ok,"fixed_delay_consistent":delay_ok})
    return checks


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output-dir",type=Path,required=True)
    a=p.parse_args()
    a.output_dir.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter()
    manifest=json.loads(SPLIT.read_text())
    with tempfile.TemporaryDirectory() as stage:
        train,val=load_dev(ROOT/"data/raw/rcaeval",manifest,Path(stage))
        train_rows=evaluate(train,CANDIDATES)
        train_summary={k:summarize(v) for k,v in train_rows.items()}
        selected,train_feasible=pick(train_summary)
        freeze={"selected":selected,"config":CANDIDATES[selected],"train_feasible":train_feasible,
                "split_sha256":hashlib.sha256(SPLIT.read_bytes()).hexdigest()}
        (a.output_dir/"frozen_candidate.json").write_text(json.dumps(freeze,indent=2,allow_nan=False))
        val_rows=evaluate(val,{selected:CANDIDATES[selected]})
        val_summary={k:summarize(v) for k,v in val_rows.items()}
        checks=invariance(train,CANDIDATES[selected])+invariance(val,CANDIDATES[selected])
    checks_pass=all(c["prefix_invariant"] and c["future_mutation_invariant"] and c["fixed_delay_consistent"] for c in checks)
    val_pass=feasible(val_summary[selected],val_summary["legacy"])
    result={"schema_version":1,"audit_id":"RCA-04","scientific_gate":"HOLD",
            "engineering_screen":"PASS" if train_feasible and val_pass and checks_pass else "HOLD",
            "criteria":{"early_max_per_system":EARLY_MAX,"timely_min_per_system":TIMELY_MIN,"timely_window_sec":TIMELY_WINDOW},
            "freeze":freeze,"validation_screen_pass":val_pass,"invariance_pass":checks_pass,
            "train":train_summary,"validation":val_summary,"invariance":checks,
            "development_cases":200,"test_cases_evaluated":0,"execution_mode":"precomputed_offline",
            "wall_sec":time.perf_counter()-start}
    for name,payload in (("RCA-04_evidence.json",result),("RCA-04_incidents.json",{"train":train_rows,"validation":val_rows})):
        (a.output_dir/name).write_text(json.dumps(payload,indent=2,allow_nan=False))
    print(json.dumps({"engineering_screen":result["engineering_screen"],"selected":selected,
        "train_feasible":train_feasible,"validation_screen_pass":val_pass,"invariance_pass":checks_pass,
        "train_legacy":train_summary["legacy"]["overall"],"train_candidate":train_summary[selected]["overall"],
        "val_legacy":val_summary["legacy"]["overall"],"val_candidate":val_summary[selected]["overall"],
        "val_systems":val_summary[selected]["by_system"],"test_cases_evaluated":0},indent=2,allow_nan=False))
    # A HOLD is a valid scientific result, not a process failure. Invariance failure is technical failure.
    return 0 if checks_pass else 1


if __name__=="__main__": raise SystemExit(main())
