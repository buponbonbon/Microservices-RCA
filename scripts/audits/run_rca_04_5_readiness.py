"""RCA-04.5: bounded development sensitivity and blind external eligibility.
No new outcome evaluation on TT/FSE or original OB/SS test.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import hashlib
import importlib.util
from functools import partial
import io
import json
from pathlib import Path
import tarfile
import tempfile
import time
import zipfile
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from scripts.audits.run_rca_04_4_schema import acquire,safe_name,MAX_ENTRIES,MAX_MEMBER,MAX_TOTAL
from scripts.audits.run_rca_04_development import ROOT,SPLIT,load_dev
from scripts.audits.run_rca_04_3_matched_deadline import detect
from src.data.rcaeval_adapter import load_rcaeval_suite, _case_names, anonymize_case_id, infer_system_id
from src.evaluation.matched_deadline import BACKENDS,load_baro,rank_at,paired,summarize
from src.replay.first_alert import prefix_at

def digest_file(f):
    h=hashlib.sha256()
    for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def write(out,name,data):
    p=out/name
    temp=p.with_suffix(".tmp")
    temp.write_text(json.dumps(data,indent=2,allow_nan=False))
    temp.replace(p)

def exact_overlap(tt,dev_root,dev_ids):
    # No reading original test file contents. Compare exact bytes, not semantic duplicates.
    fingerprints=defaultdict(list)
    for suite in ("RE1-OB","RE1-SS"):
        for p in sorted((dev_root/suite).rglob("*.csv")):
            if p.name not in ("data.csv","simple_data.csv"): continue
            name,_=_case_names(p.parent)
            cid=anonymize_case_id(name,infer_system_id(suite),suite)
            if cid not in dev_ids: continue
            with p.open("rb") as f: fingerprints[digest_file(f)].append((cid,p.name))
    found=[]; tt_hashes=defaultdict(list); ids=set()
    with zipfile.ZipFile(tt) as z:
        infos=z.infolist()
        if len(infos)>MAX_ENTRIES or sum(i.file_size for i in infos)>MAX_TOTAL: raise ValueError("TT inventory bound")
        for i in infos:
            p=safe_name(i.filename)
            if i.file_size>MAX_MEMBER: raise ValueError("TT member bound")
            if i.is_dir() or p.name not in ("data.csv","simple_data.csv"): continue
            name,_=_case_names(Path(str(p.parent)))
            cid=anonymize_case_id(name,"train_ticket","RE1-TT")
            if (cid,p.name) in ids: raise ValueError("duplicate TT member")
            ids.add((cid,p.name))
            with z.open(i) as f: h=digest_file(f)
            tt_hashes[h].append((cid,p.name))
            if h in fingerprints: found.append({"tt":(cid,p.name),"development":fingerprints[h]})
    return {"dev_files":sum(map(len,fingerprints.values())),"tt_files":len(ids),"tt_cases":len({x[0] for x in ids}),
            "cross_exact_matches":found,"tt_cross_case_exact_duplicates":[v for v in tt_hashes.values() if len({x[0] for x in v})>1],
            "scope":"exact CSV bytes only; no semantic duplicate or sealed test check"}

def metric_clock(data):
    p=pq.ParquetFile(io.BytesIO(data))
    schema=p.schema_arrow
    if "time" not in schema.names or "service_name" not in schema.names:
        return {"schema":str(schema),"supported":False}
    if not pa.types.is_timestamp(schema.field("time").type) or schema.field("time").type.tz is None:
        return {"schema":str(schema),"supported":False}
    df=p.read(columns=["time","service_name"]).to_pandas()
    t=pd.to_datetime(df.time,utc=True).dropna()
    u=np.unique(t.astype("int64").to_numpy().astype(float)*{"s":1.,"ms":1e-3,"us":1e-6,"ns":1e-9}[schema.field("time").type.unit])
    if not len(u): return {"supported":False}
    return {"supported":True,"rows":len(df),"time_min":float(u[0]),"time_max":float(u[-1]),
            "unique_times":len(u),"max_gap_sec":float(np.diff(u).max()) if len(u)>1 else None,
            "median_step_sec":float(np.median(np.diff(u))) if len(u)>1 else None,
            "services":sorted(set(df.service_name.dropna().astype(str)))}

def utc_seconds(x):
    t=pd.Timestamp(x)
    if pd.isna(t) or t.tzinfo is None: raise ValueError("Require timezone-aware explicit clock")
    return t.timestamp()

def fse_inventory(path):
    # Whitelist exact dataset paths; do not read conclusion, rankings, vendor fixtures or metric values.
    groups=defaultdict(dict); docs={}; count=0; size=0; seen=set()
    allowed={"normal_metrics.parquet","abnormal_metrics.parquet","injection.json"}
    with tarfile.open(path,"r|gz") as tar:
        for m in tar:
            p=safe_name(m.name); count+=1; size+=m.size
            if count>MAX_ENTRIES or size>MAX_TOTAL or m.size>MAX_MEMBER or m.name in seen: raise ValueError("Tar bounds or duplicate")
            seen.add(m.name)
            if not m.isfile(): continue
            parts=p.parts
            if len(parts)==2 and p.name in {"README.md","ARTIFACT_COMPLIANCE.md","FULL_REPRODUCTION.md","LICENSE"} and m.size<200000:
                raw=tar.extractfile(m).read()
                # Store only evidence for source/selection/license terms, not published outcomes.
                lines=raw.decode("utf-8",errors="replace").splitlines()
                docs[p.name]={"sha256":hashlib.sha256(raw).hexdigest(),
                    "relevant_lines":[l[:350] for l in lines if any(k in l.lower() for k in ("license","zenodo","reduced","subset","sampled","raw-data","raw data","selection","dataset"))][:35]}
            if len(parts)==7 and tuple(parts[1:5])==("reproduction","data","rcabench-platform-v2","data") and parts[5]=="rcabench":
                # Path structure with folder + file has eight components; handled below.
                pass
            if len(parts)!=8 or tuple(parts[1:6])!=("reproduction","data","rcabench-platform-v2","data","rcabench"): continue
            folder=parts[6]
            groups[folder].setdefault("files",[]).append(p.name)
            if p.name not in allowed: continue
            data=tar.extractfile(m).read()
            if p.name=="injection.json":
                j=json.loads(data)
                gt=j.get("ground_truth",{}).get("service")
                groups[folder]["oracle"]={"start":j.get("start_time"),"end":j.get("end_time"),
                     "services":gt if isinstance(gt,list) and all(isinstance(v,str) for v in gt) else None,
                     "task_id":j.get("task_id"),"benchmark":j.get("benchmark")}
            else: groups[folder][p.name]=metric_clock(data)
    result=[]
    for name,g in sorted(groups.items()):
        a,b=g.get("normal_metrics.parquet",{}),g.get("abnormal_metrics.parquet",{})
        o=g.get("oracle",{})
        row={"incident_sha256":hashlib.sha256(name.encode()).hexdigest(),"files":sorted(g["files"]),
             "normal":{k:v for k,v in a.items() if k!="services"},"abnormal":{k:v for k,v in b.items() if k!="services"},
             "single_service_label":bool(o.get("services") and len(set(o["services"]))==1),
             "oracle_present":bool(o),"task_id_sha256":hashlib.sha256(str(o["task_id"]).encode()).hexdigest() if o.get("task_id") else None,
             "benchmark":o.get("benchmark"),"clock_support":False}
        if row["single_service_label"]:
            row["root_in_both_metric_service_sets"]=o["services"][0] in a.get("services",[]) and o["services"][0] in b.get("services",[])
        if a.get("supported") and b.get("supported"):
            row["normal_to_abnormal_gap_sec"]=b["time_min"]-a["time_max"]
            try:
                inj=utc_seconds(o["start"])
                row.update(pre_sec=inj-a["time_min"],post_sec=b["time_max"]-inj,
                           normal_end_relative=a["time_max"]-inj,abnormal_start_relative=b["time_min"]-inj)
                row["clock_support"]=bool(row["pre_sec"]>=120 and row["post_sec"]>=120 and a["time_max"]<inj<=b["time_max"])
            except (KeyError,ValueError,TypeError): pass
        result.append(row)
    return {"incident_folders":len(result),"paired_metrics":sum("normal_metrics.parquet" in r["files"] and "abnormal_metrics.parquet" in r["files"] for r in result),
            "oracle_count":sum(r["oracle_present"] for r in result),"single_service_count":sum(r["single_service_label"] for r in result),
            "clock_support_count":sum(r["clock_support"] for r in result),
            "root_in_both_count":sum(r.get("root_in_both_metric_service_sets",False) for r in result),
            "docs":docs,"incidents":result,"eligibility":"HOLD: verify continuity, original subset provenance and embedded data rights; no automatic PASS"}

def variant_audit(train,val,stage,baro):
    raw={b.record.case_id:b for b in train+val}
    # load_dev staged only 200 development cases. Remove raw copy only in temporary stage for derived loading.
    derived={}
    for suite in ("RE1-OB","RE1-SS"):
        root=stage/suite
        for p in list(root.rglob("data.csv")):
            if (p.parent/"simple_data.csv").is_file(): p.unlink()
            else:
                # Exclude this unpaired incident from derived copy, not from full original cohort.
                (p.parent/"inject_time.txt").unlink(missing_ok=True); p.unlink()
        if not list(root.rglob("simple_data.csv")): continue
        bs,failed=load_rcaeval_suite(root,suite)
        if failed: raise ValueError("Derived loader failure")
        derived.update({b.record.case_id:b for b in bs})
    if not set(derived)<=set(raw): raise ValueError("Derived cohort escaped development")
    rows=[]; inventory=[]
    for cid,b in sorted(derived.items()):
        a=raw[cid]; r=a.record; d=b.record; o=a.oracle
        if b.oracle!=o: raise ValueError("Variant oracle mismatch")
        common=tuple(sorted(set(r.candidate_services)&set(d.candidate_services)))
        inventory.append({"case_id":cid,"system":r.system_id,"raw_services":len(r.candidate_services),"derived_services":len(d.candidate_services),
            "raw_only":sorted(set(r.candidate_services)-set(d.candidate_services)),
            "derived_only":sorted(set(d.candidate_services)-set(r.candidate_services)),
            "root_in_common":o.root_cause_service in common,
            "same_clock":bool(np.array_equal(r.telemetry.event_time.to_numpy(),d.telemetry.event_time.to_numpy()))})
        alert=detect(r,"std") # Fixed raw alert: isolate representation, not detector change.
        cutoff=o.fault_injection_time+120
        scenario=hashlib.sha256(json.dumps([r.system_id,o.root_cause_service,o.fault_family]).encode()).hexdigest()[:20]
        for backend in BACKENDS:
            for name,record in (("raw_native",r),("derived_native",d),("raw_common",replace(r,candidate_services=common)),("derived_common",replace(d,candidate_services=common))):
                for arm,anchor in (("O",o.fault_injection_time),("A",alert)):
                    if anchor is None or anchor>cutoff: status="NO_ALERT_BY_DEADLINE"
                    elif record.telemetry.event_time.max()<cutoff: status="CENSORED"
                    else:
                        v=rank_at(record,anchor,cutoff,backend,baro)
                        status="EXECUTION_FAILURE" if v["error"] else "ABSTAIN" if v["top"] is None else "CORRECT" if v["top"]==o.root_cause_service else "WRONG"
                    rows.append({"case_id":cid,"system":r.system_id,"scenario":scenario,"variant":name,"backend":backend,"arm":arm,"status":status})
        if len(inventory)%25==0: print("Variant pairs:",len(inventory),flush=True)
    summary={}
    for backend in BACKENDS:
        summary[backend]={}
        for name in ("raw_native","derived_native","raw_common","derived_common"):
            ar={arm:[r for r in rows if r["backend"]==backend and r["variant"]==name and r["arm"]==arm] for arm in ("O","A")}
            if ar["O"]: summary[backend][name]={"O":summarize(ar["O"]),"A":summarize(ar["A"]),"O-A":paired(ar["O"],ar["A"])}
    return {"development_cases":len(raw),"paired_cases":len(derived),"unpaired_cases":len(raw)-len(derived),
            "inventory":inventory,"summary":summary,"ledger":rows,"failures":sum(r["status"]=="EXECUTION_FAILURE" for r in rows),
            "scope":"raw STD alert fixed; common services but not identical metric columns; derived provenance not certified causal"}

def load_core(path):
    p=Path(path)/"baro/_bocpd.py"
    data=p.read_bytes()
    if hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()!="e07b0420c3f4cf3d2a3dc91af211934449ab4855": raise ValueError("BOCPD blob mismatch")
    spec=importlib.util.spec_from_file_location("pinned_bocpd",p)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod

def bocpd_smoke(record,core):
    # Deliberately bounded compatibility smoke only: 4 header-selected columns,
    # 120-row frozen reference, next 60 rows, short-run posterior >= .5.
    f=record.telemetry.iloc[:180]
    if len(f)<120: return None
    cols=sorted(c for c in f if c!="event_time" and ("latency" in c or "_error" in c))[:4]
    if not cols or len(f)<=120: return None
    x=f[cols].replace([np.inf,-np.inf],np.nan).ffill().fillna(0.).to_numpy(dtype=float)
    lo=x[:120].min(axis=0); span=x[:120].max(axis=0)-lo
    keep=span>0
    if not keep.any(): return None
    y=(x[:,keep]-lo[keep])/span[keep]
    post=y[120:]
    R,_=core.online_changepoint_detection(post,partial(core.constant_hazard,50),core.MultivariateT(dims=post.shape[1]))
    if not np.isfinite(R).all(): raise ValueError("Nonfinite BOCPD posterior")
    # Do not use initial transient or inferred changepoint timestamp as alarm.
    for i in range(5,len(post)+1):
        if R[:4,i].sum()>=.5: return float(f.event_time.iloc[119+i])
    return None

def smoke_checks(train,val,core):
    out=[]
    for part,bs in (("train",train),("validation",val)):
        for system in sorted({b.record.system_id for b in bs}):
            for b in [x for x in bs if x.record.system_id==system][:2]:
                r=b.record; start=time.monotonic()
                try:
                    a=bocpd_smoke(r,core)
                    cut=a if a is not None else float(r.telemetry.event_time.iloc[min(149,len(r.telemetry)-1)])
                    p=prefix_at(r,cut); m=r.telemetry.copy()
                    m.loc[m.event_time>cut,[c for c in m if c!="event_time"]]=999999.
                    x=bocpd_smoke(replace(r,telemetry=p),core); y=bocpd_smoke(replace(r,telemetry=m),core)
                    ok=x==a and (y==a if a is not None else y is None or y>cut)
                    out.append({"case_id":r.case_id,"partition":part,"system":system,"alert":a,"prefix_mutation_pass":ok,"wall_sec":time.monotonic()-start})
                except Exception as e: out.append({"case_id":r.case_id,"prefix_mutation_pass":False,"error":type(e).__name__})
    return out

def main(argv=None):
    p=argparse.ArgumentParser(); p.add_argument("--upstream",type=Path,required=True);p.add_argument("--bocpd",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args(argv);out=args.output;out.mkdir(parents=True,exist_ok=False)
    manifest=json.loads(SPLIT.read_text()); ids=set(manifest["splits"]["train"]["case_ids"])|set(manifest["splits"]["val"]["case_ids"])
    result={"scientific_gate":"HOLD","original_test_cases_evaluated":0,"independent_outcomes_evaluated":0}
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp); raw=ROOT/"data/raw/rcaeval"
        tt=tmp/"tt.zip"; result["tt_provenance"]=acquire("tt",tt)
        result["overlap"]=exact_overlap(tt,raw,ids); write(out,"blind_overlap.json",result["overlap"])
        fse=tmp/"fse.tar.gz"; result["fse_provenance"]=acquire("fse",fse)
        result["fse"]=fse_inventory(fse); write(out,"fse_inventory.json",result["fse"])
        stage=tmp/"dev"; train,val=load_dev(raw,manifest,stage)
        result["bocpd_smoke"]=smoke_checks(train,val,load_core(args.bocpd)); write(out,"bocpd_smoke.json",result["bocpd_smoke"])
        v=variant_audit(train,val,stage,load_baro(args.upstream)); write(out,"variant_audit.json",v)
        result["variant"]={k:x for k,x in v.items() if k not in ("ledger","inventory")}
    result["status"]="READINESS_REVIEW_REQUIRED"
    write(out,"RCA-04.5_evidence.json",result)
    print(json.dumps({**result,"fse":{k:v for k,v in result["fse"].items() if k not in ("incidents","docs")}},indent=2,allow_nan=False))
    return 0 if not result["variant"]["failures"] else 1
if __name__=="__main__": raise SystemExit(main())
