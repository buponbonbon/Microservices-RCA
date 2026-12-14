"""MM-01 bounded real multimodal schema and feature smoke test. No fitting/evaluation."""
import hashlib,json,re,os
from pathlib import Path
from urllib.request import urlopen,Request
from collections import Counter
import pandas as pd
import numpy as np
from huggingface_hub import HfApi,hf_hub_download
REPO="phamquiluan/RCAEval"
OUT=Path("cloud-evidence/mm01")
OUT.mkdir(parents=True,exist_ok=True)
def sha(p):
 h=hashlib.sha256()
 with open(p,"rb") as f:
  for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
 return h.hexdigest()
def save(name,x): (OUT/name).write_text(json.dumps(x,indent=2,allow_nan=False,default=str)+"\n")
api=HfApi();info=api.dataset_info(REPO,revision="8b6c06a7a15bcecdbf70b611a13b789c5925dc17",files_metadata=True);rev=info.sha
files={s.rfilename:s.size for s in info.siblings}
if not rev or not re.fullmatch(r"[0-9a-f]{40}",rev):raise ValueError("Missing immutable revision")
def get(path,cap):
 size=files.get(path)
 if size is None or size<=0 or size>cap:raise ValueError("Missing/oversize metadata:"+path)
 p=Path(hf_hub_download(REPO,path,repo_type="dataset",revision=rev))
 if p.stat().st_size!=size:raise ValueError("Size mismatch")
 return p,{"path":path,"bytes":size,"sha256":sha(p)}
p,ix=get("cases.parquet",5_000_000);df=pd.read_parquet(p)
required={"case","dataset","system","root_cause_service","fault","repetition","inject_time","has_logs","has_traces"}
if not required<=set(df.columns) or not df.case.is_unique:raise ValueError("Index schema")
# Preassign entire scenario groups to train/dev/test using stable hashes; no held-out telemetry fetched.
x=df[df.dataset.isin(["RE2-OB","RE2-SS","RE2-TT","RE3-OB","RE3-SS","RE3-TT"])].copy()
x["group"]=x[["system","root_cause_service","fault"]].astype(str).agg("|".join,axis=1)
x["group_hash"]=x.group.map(lambda g:hashlib.sha256(("mm-split-v1|"+g).encode()).hexdigest())
# Within each system, allocate groups by deterministic hash; preserve all repeats and suites in same group.
mapping={}
for sys,g in x.groupby("system"):
 groups=sorted(set(g.group_hash));n=len(groups);a=max(1,int(.6*n));b=max(a+1,int(.8*n))
 for i,k in enumerate(groups):mapping[k]="train" if i<a else "validation" if i<b else "test"
x["split"]=x.group_hash.map(mapping)
assert not x.groupby("group_hash").split.nunique().gt(1).any()
# Smoke sample: one train group per system in RE2, first repeat by hash (no score/outcome selection).
selected=[]
for dataset in ["RE2-OB","RE2-SS","RE2-TT"]:
 d=x[(x.dataset==dataset)&(x.split=="train")&x.has_logs].sort_values(["group_hash","repetition","case"])
 if dataset!="RE2-SS":d=d[d.has_traces]
 selected.extend(d.groupby("group_hash",sort=True).head(1).head(2).to_dict("records"))
save("manifest.json",{"revision":rev,"index":ix,"total_index":len(df),"multisource":len(x),
 "dataset_counts":x.groupby("dataset").size().to_dict(),"availability":x.groupby(["dataset","has_logs","has_traces"]).size().reset_index(name="n").to_dict("records"),
 "split_counts":x.groupby(["dataset","split"]).size().reset_index(name="n").to_dict("records"),
 "split_manifest":x[["case","dataset","group_hash","split"]].to_dict("records"),
 "sample":[{"case":r["case"],"dataset":r["dataset"],"group_hash":r["group_hash"]} for r in selected]})
assert len(selected)==6
results=[]
for r in selected:
 case=r["case"];assert re.fullmatch(r"[A-Za-z0-9_.-]+",case)
 entry={"case":case,"dataset":r["dataset"],"modalities":{},"status":"REVIEW"}
 try:
  for name in ["metrics","logs"]+(["traces"] if r["has_traces"] else []):
   p,prov=get(case+"/"+name+".parquet",120_000_000)
   import pyarrow.parquet as pq
   pf=pq.ParquetFile(p); cols=pf.schema_arrow.names
   ts="timestamp" if name=="logs" else "time"
   if ts not in cols:raise ValueError("No timestamp:"+name)
   # Inspect only one bounded batch, not full raw table. Values never exported.
   batch=next(pf.iter_batches(batch_size=4096));d=batch.to_pandas()
   raw=d[ts]
   # Arrow datetime integer representation depends on resolution; convert explicitly.
   if pd.api.types.is_datetime64_any_dtype(raw.dtype):
    parsed=pd.to_datetime(raw,errors="coerce",utc=True)
    t=pd.Series((parsed-pd.Timestamp("1970-01-01",tz="UTC")).dt.total_seconds(),index=raw.index)
   else:
    t=pd.to_numeric(raw,errors="coerce")
    if name=="traces" and not np.isfinite(t).any() and raw.dropna().astype(str).str.contains(r"\d{4}-\d{2}-\d{2}").all():
     parsed=pd.to_datetime(raw,errors="coerce",utc=True,format="mixed")
     t=(parsed-pd.Timestamp("1970-01-01",tz="UTC")).dt.total_seconds()
   if name=="traces":
    # Diagnose against independently observed metrics clock, not an assumed anchor unit.
    metric=entry["modalities"]["metrics"]
    lo=metric["timestamp_min"]-86400;hi=metric["timestamp_max"]+86400
    valid=int(np.isfinite(t).sum())
    entry["trace_clock_diagnostic"]={"dtype":str(raw.dtype),"arrow_type":str(pf.schema_arrow.field(ts).type),"numeric_min":float(t.min()) if valid else None,"numeric_max":float(t.max()) if valid else None,"metric_clock_bounds":[lo,hi],"index_anchor":str(r["inject_time"])}
    # Inspect explicit span-start columns and raw clock representation; never infer today's date.
    entry["trace_clock_diagnostic"]["schema"]={f.name:str(f.type) for f in pf.schema_arrow}
    entry["trace_clock_diagnostic"]["clock_samples"]=raw.dropna().astype(str).head(5).tolist()
    for alt in ("startTime","start_time","startTimeUnixNano","timestamp"):
     if alt not in d:continue
     a=pd.to_numeric(d[alt],errors="coerce")
     n=int(np.isfinite(a).sum())
     scales=[s for s in (1,1e3,1e6,1e9) if n==len(d) and int((a/s).between(metric["timestamp_min"],metric["timestamp_max"]).sum())==n]
     entry["trace_clock_diagnostic"].setdefault("alternatives",{})[alt]={"min":float(a.min()) if n else None,"max":float(a.max()) if n else None,"scales":scales}
    matches=[scale for scale in (1,1e3,1e6,1e9) if valid and int((t/scale).between(lo,hi).sum())==valid]
    # Fourth-run evidence: display time is HH:MM; startTime is epoch microseconds.
    # Require explicit independent millisecond clock agreement, no inferred offset.
    if "startTime" not in d or "startTimeMillis" not in d:
     raise ValueError("Missing explicit span clocks")
    us=pd.to_numeric(d["startTime"],errors="coerce")
    ms=pd.to_numeric(d["startTimeMillis"],errors="coerce")
    if not np.isfinite(us).all() or not np.isfinite(ms).all():
     raise ValueError("Nonfinite span clocks")
    t=us/1e6
    delta=(t-ms/1e3).abs()
    entry["trace_clock_diagnostic"].update({"selected_clock":"startTime","scale":1e6,"max_clock_delta_seconds":float(delta.max()),"display_clock_ignored":True})
    if not delta.le(.00101).all():
     raise ValueError("Span microsecond/millisecond clocks disagree")
    if not t.between(metric["timestamp_min"],metric["timestamp_max"]).all():
     raise ValueError("Span starts outside observed metrics window")
   finite=int(np.isfinite(t).sum())
   feature={}
   if name=="metrics":
    num=d.drop(columns=[ts]).apply(pd.to_numeric,errors="coerce")
    vals=num.to_numpy(dtype=float)
    feature={"metric_columns":len(num.columns),"nonmissing_values":int(np.isfinite(vals).sum()),"median_feature_count":int(num.median().notna().sum())}
   elif name=="logs":
    if not {"container_name","message"}<=set(cols):raise ValueError("Log schema")
    msg=d.message.fillna("").astype(str)
    feature={"unique_services_in_batch":int(d.container_name.nunique()),"nonempty_messages":int(msg.str.len().gt(0).sum()),"token_count":int(msg.str.split().str.len().sum())}
   else:
    if not {"serviceName","duration","spanID","parentSpanID"}<=set(cols):raise ValueError("Trace schema")
    dur=pd.to_numeric(d.duration,errors="coerce")
    feature={"unique_services_in_batch":int(d.serviceName.nunique()),"finite_duration":int(np.isfinite(dur).sum()),"nonempty_parents":int(d.parentSpanID.fillna("").astype(str).str.len().gt(0).sum())}
   entry["modalities"][name]={**prov,"rows":pf.metadata.num_rows,"columns":cols,"batch_rows":len(d),"finite_timestamps":finite,"timestamp_min":float(t.min()) if finite else None,"timestamp_max":float(t.max()) if finite else None,"features_smoke":feature}
   if finite==0:raise ValueError("No finite timestamps")
  entry["status"]="PASS"
 except Exception as e:entry["error"]=str(e)[:300]
 results.append(entry);save("schema_feature_smoke.json",results)
 print(r["dataset"],entry["status"],list(entry["modalities"]),flush=True)
save("summary.json",{"source_revision":rev,"attempted":len(results),"passed":sum(r["status"]=="PASS" for r in results),"no_training":True,"heldout_telemetry_downloaded":0,"scope":"bounded feature schema smoke; no RCA scores; timestamp units/service mapping not yet validated"})
if any(r["status"]!="PASS" for r in results):raise SystemExit(1)
