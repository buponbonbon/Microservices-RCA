"""MM-01B: independent bounded feature smoke using verified previous sample.
No fitting. No held-out telemetry. Oracle-aligned retrospective windows only.
"""
import argparse
from collections import Counter, defaultdict
import hashlib, json, math, re, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download

REPO="phamquiluan/RCAEval"
REV="8b6c06a7a15bcecdbf70b611a13b789c5925dc17"
ZIP_SHA="424bd9925b4c577e4b3cae7c535375cef03a4badf46b7bc96be4d55d68c1b3a0"
MODS=("metrics","logs","traces")
TOKEN=re.compile(r"[a-zA-Z][a-zA-Z0-9_]{1,39}")
SUFFIX=re.compile(r"(?:cpu|mem|diskio|socket|workload|error|latency-[0-9]+)")
BINS=64
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()
def save(p,obj):p.write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")
def canonical(dataset,mod,name):
    if not isinstance(name,str) or not name or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*",name):raise ValueError("Unsupported service name")
    # Official TORAI source uses this exact trace alias; no fuzzy matches.
    return "frontend" if dataset=="RE2-OB" and mod=="traces" and name=="frontendservice" else name
def metric_service(dataset,column):
    if "_" not in column:raise ValueError("Missing metric suffix: "+column)
    svc,suffix=column.rsplit("_",1)
    if not SUFFIX.fullmatch(suffix):raise ValueError("Unreviewed metric suffix: "+column)
    return canonical(dataset,"metrics",svc)
def times(d,mod):
    if mod=="traces":
        t=pd.to_numeric(d.startTime,errors="coerce")/1e6
        ms=pd.to_numeric(d.startTimeMillis,errors="coerce")/1e3
        if not (t-ms).abs().le(.00101).all():raise ValueError("Span clock mismatch")
    else:
        raw=d["timestamp" if mod=="logs" else "time"]
        t=(pd.to_datetime(raw,utc=True,errors="coerce")-pd.Timestamp("1970-01-01",tz="UTC")).dt.total_seconds() if pd.api.types.is_datetime64_any_dtype(raw.dtype) else pd.to_numeric(raw,errors="coerce")
    if not np.isfinite(t).all():raise ValueError("Nonfinite clock")
    return t
def windows(t,a):
    return ((t>=a-120)&(t<a),(t>=a)&(t<a+120))
def rate_delta(a,b):return abs(math.log1p(b)-math.log1p(a))
def hist_delta(a,b):
    if not a.sum() or not b.sum():return None
    return float(.5*np.abs(a/a.sum()-b/b.sum()).sum())
def tokens(msg):
    # Deterministic small hashed bag of words, no raw log export.
    return [int.from_bytes(hashlib.blake2b(t.lower().encode(),digest_size=4).digest(),"big")%BINS for t in TOKEN.findall(str(msg)[:1024])[:64]]
def acquire(prov):
    path=prov["path"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/(metrics|logs|traces)\.parquet|cases\.parquet",path):raise ValueError("Unexpected path")
    if not 0<prov["bytes"]<=120_000_000:raise ValueError("Byte cap")
    p=Path(hf_hub_download(REPO,path,repo_type="dataset",revision=REV))
    if p.stat().st_size!=prov["bytes"] or sha(p)!=prov["sha256"]:raise ValueError("Source bytes changed")
    return p
def metric_features(p,dataset,anchor):
    pf=pq.ParquetFile(p)
    if pf.metadata.num_rows>5_000_000:raise ValueError("Row cap")
    d=pf.read().to_pandas()
    t=times(d,"metrics");pre,post=windows(t,anchor)
    svc=defaultdict(list);mapping={}
    for c in d.columns:
        if c=="time":continue
        s=metric_service(dataset,c);mapping[c]=s
        v=pd.to_numeric(d[c],errors="coerce")
        a=v[pre&np.isfinite(v)];b=v[post&np.isfinite(v)]
        if len(a) and len(b):
            ma,mb=float(a.median()),float(b.median())
            scale=max(abs(ma),abs(mb),float((a-ma).abs().median()),1e-12)
            svc[s].append((abs(mb-ma)/scale,len(a),len(b)))
        else:svc[s] # retain candidate even if no usable values
    features={s:{"available":bool(v),"columns_valid":len(v),"median_shift_max":max((x[0] for x in v),default=None),
                 "median_shift_mean":float(np.mean([x[0] for x in v])) if v else None,
                 "pre_observations":sum(x[1] for x in v),"post_observations":sum(x[2] for x in v)} for s,v in svc.items()}
    return features,mapping
def event_features(p,dataset,anchor,mod):
    pf=pq.ParquetFile(p)
    if pf.metadata.num_rows>5_000_000:raise ValueError("Row cap")
    seen=set();counts=[Counter(),Counter()];hist=[defaultdict(lambda:np.zeros(BINS,dtype=np.int64)) for _ in range(2)]
    durs=[defaultdict(list),defaultdict(list)]
    spans=[{},{}];parents=[[],[]];dupes=[set(),set()]
    key="container_name" if mod=="logs" else "serviceName"
    columns=["timestamp",key,"message"] if mod=="logs" else ["startTime","startTimeMillis",key,"duration","traceID","spanID","parentSpanID"]
    for batch in pf.iter_batches(columns=columns,batch_size=16384):
        d=batch.to_pandas();t=times(d,mod)
        for w,mask in enumerate(windows(t,anchor)):
            for raw,part in d[mask].groupby(key,dropna=False):
                s=canonical(dataset,mod,raw);seen.add(s);counts[w][s]+=len(part)
                if mod=="logs":
                    for msg in part.message.fillna(""):
                        for b in tokens(msg):hist[w][s][b]+=1
                else:
                    v=pd.to_numeric(part.duration,errors="coerce")
                    durs[w][s].extend(np.log1p(v[np.isfinite(v)&(v>=0)]).tolist())
                    # Edges restricted to known trace+span IDs in this same window.
                    for tr,sp,pa in zip(part.traceID,part.spanID,part.parentSpanID):
                        if pd.isna(tr) or pd.isna(sp) or not str(tr) or not str(sp):continue
                        k=(str(tr),str(sp))
                        if k in spans[w]:dupes[w].add(k)
                        else:spans[w][k]=s
                        if not pd.isna(pa) and str(pa):parents[w].append((k,(str(tr),str(pa)),s))
    inbound=[Counter(),Counter()];outbound=[Counter(),Counter()]
    if mod=="traces":
        for w in range(2):
            for child,parent,s in parents[w]:
                if child in dupes[w] or parent in dupes[w] or parent not in spans[w]:continue
                src=spans[w][parent]
                if src!=s:outbound[w][src]+=1;inbound[w][s]+=1
    result={}
    for s in sorted(seen):
        a,b=counts[0][s],counts[1][s]
        row={"available":True,"pre_count":a,"post_count":b,"count_shift":rate_delta(a,b)}
        if mod=="logs":row["token_distribution_shift"]=hist_delta(hist[0][s],hist[1][s])
        else:
            av,bv=durs[0][s],durs[1][s]
            row.update({"duration_log_median_shift":abs(float(np.median(bv))-float(np.median(av))) if av and bv else None,
                        "duration_samples_pre":len(av),"duration_samples_post":len(bv),
                        "incoming_edge_shift":rate_delta(inbound[0][s],inbound[1][s]),
                        "outgoing_edge_shift":rate_delta(outbound[0][s],outbound[1][s])})
        result[s]=row
    return result
def combine(features):
    candidates=sorted(set().union(*(set(x) for x in features.values())))
    return [{"service":s,"modalities":{m:features.get(m,{}).get(s,{"available":False}) for m in MODS}} for s in candidates]
def smoke(archive,out):
    if sha(archive)!=ZIP_SHA:raise ValueError("Original evidence archive hash mismatch")
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise ValueError("Archive CRC")
        manifest=json.loads(z.read("mm01/manifest.json"));audits=json.loads(z.read("mm01/full_window_audit.json"))
    if manifest["revision"]!=REV or len(audits)!=6:raise ValueError("Sample mismatch")
    sample={r["case"]:r for r in manifest["sample"]};splits={r["case"]:r["split"] for r in manifest["split_manifest"]}
    if {a["case"] for a in audits}!=set(sample) or any(splits[c]!="train" for c in sample):raise ValueError("Nontraining case")
    idx=pd.read_parquet(acquire(manifest["index"]));idx=idx.set_index("case",verify_integrity=True)
    evidence=[];rows=[]
    for a in audits:
        case=a["case"];dataset=a["dataset"];anchor=a["anchor"]
        if a["status"]!="REVIEW_MAPPING" or dataset!=sample[case]["dataset"] or float(idx.loc[case,"inject_time"])!=anchor:raise ValueError("Prior audit mismatch")
        features={};mapping={}
        for mod,prov in a["modalities"].items():
            if prov["path"]!=case+"/"+mod+".parquet":raise ValueError("Cross-case input")
            p=acquire(prov)
            if mod=="metrics":features[mod],mapping=metric_features(p,dataset,anchor)
            else:features[mod]=event_features(p,dataset,anchor,mod)
        candidates=combine(features)
        # Cross-check exact per-modality candidate sets against prior full-window audit,
        # not the label or fuzzy prefix lookup.
        for mod,prov in a["modalities"].items():
            names=set(prov["pre_counts"])|set(prov["post_counts"])
            expected={metric_service(dataset,k) if mod=="metrics" else canonical(dataset,mod,k) for k in names}
            if set(features[mod])!=expected:raise ValueError("Candidate set mismatch "+mod)
        # Ground truth accessed only after feature vectors/candidate set constructed.
        root=str(idx.loc[case,"root_cause_service"])
        root_present=root in {r["service"] for r in candidates}
        rec={"case":case,"dataset":dataset,"candidate_count":len(candidates),"root_in_candidates":root_present,
             "modality_service_counts":{m:sum(r["modalities"][m]["available"] for r in candidates) for m in MODS},
             "metric_columns_mapped":len(mapping),"metric_only_services":sum(r["modalities"]["metrics"]["available"] and not r["modalities"]["logs"]["available"] and not r["modalities"]["traces"]["available"] for r in candidates),
             "all_three_available":sum(all(r["modalities"][m]["available"] for m in MODS) for r in candidates)}
        evidence.append(rec);rows.append({"case":case,"dataset":dataset,"features":candidates,"metric_mapping":mapping})
        save(out/"feature_smoke_partial.json",evidence)
        print(dataset,rec,flush=True)
    save(out/"feature_rows.json",rows)
    save(out/"summary.json",{"attempted":6,"completed":len(evidence),"root_candidate_coverage":sum(x["root_in_candidates"] for x in evidence),"cases":evidence,"no_training":True,"heldout_telemetry_downloaded":0,
        "scope":"six development incidents, retrospective injection-aligned windows; span duration is retrospective, not a causal prefix claim; service presence is observed event support, not verified sensor health; no RCA accuracy"})
    return 0 if all(x["root_in_candidates"] for x in evidence) else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);raise SystemExit(smoke(a.archive,a.out))
