"""Frozen 30-case train-only processed-input baseline and feature cohort."""
import argparse, hashlib, io, json, math, re, signal, time, zipfile
from collections import defaultdict
from pathlib import Path
from urllib.request import Request,urlopen
import numpy as np
import pandas as pd
from scripts.audits.mm_02b_official import (MANIFEST_SHA,RangeZip,verified,load_case,coarse,save,summarize,timeout_handler)
INDEX_URL="https://huggingface.co/datasets/phamquiluan/RCAEval/resolve/8b6c06a7a15bcecdbf70b611a13b789c5925dc17/cases.parquet"
INDEX_SHA="ec0008c90d0c97076bc98370ac824c3c5a49be95d00bd6d6044ea8061861d271"
SYSTEMS=("OB","SS","TT")
CHANNELS=("metric","logts","tracets_err","tracets_lat")
METHODS=("TORAI","MS_BARO","M","L","T","MLT_equal")
FROZEN_IDS=["re2ob_recommendationservice_mem_1","re2ob_productcatalogservice_disk_2","re2ob_recommendationservice_delay_2","re2ob_currencyservice_cpu_2","re2ob_checkoutservice_mem_3","re2ob_emailservice_socket_3","re2ob_emailservice_disk_1","re2ob_recommendationservice_disk_1","re2ob_checkoutservice_disk_2","re2ob_productcatalogservice_cpu_3","re2ss_orders_mem_3","re2ss_carts_socket_3","re2ss_orders_disk_2","re2ss_orders_cpu_3","re2ss_user_delay_3","re2ss_payment_delay_3","re2ss_payment_mem_1","re2ss_catalogue_mem_1","re2ss_carts_disk_3","re2ss_catalogue_socket_2","re2tt_ts-order-service_delay_3","re2tt_ts-auth-service_loss_3","re2tt_ts-order-service_disk_3","re2tt_ts-travel-service_disk_3","re2tt_ts-auth-service_mem_3","re2tt_ts-order-service_socket_3","re2tt_ts-order-service_mem_1","re2tt_ts-order-service_cpu_1","re2tt_ts-travel-service_socket_1","re2tt_ts-route-service_socket_2"]
def select(m):
    old={x["group_hash"] for x in m["sample"]}
    out=[]
    for s in SYSTEMS:
        groups=defaultdict(list)
        for r in m["split_manifest"]:
            if r["dataset"]=="RE2-"+s and r["split"]=="train" and r["group_hash"] not in old:groups[r["group_hash"]].append(r)
        if len(groups)<10:raise ValueError("Insufficient training groups")
        for g in sorted(groups)[:10]:
            out.append(min(groups[g],key=lambda r:hashlib.sha256(r["case"].encode()).hexdigest()))
    if [r["case"] for r in out]!=FROZEN_IDS or len({r["group_hash"] for r in out})!=30:raise ValueError("Frozen cohort mismatch")
    return out
def index():
    with urlopen(Request(INDEX_URL,headers={"User-Agent":"MM02C-train-index"}),timeout=30) as r:
        raw=r.read(31158)
    if len(raw)!=31157 or hashlib.sha256(raw).hexdigest()!=INDEX_SHA:raise ValueError("Index bytes mismatch")
    return pd.read_parquet(io.BytesIO(raw)).set_index("case",verify_integrity=True)
def identity(col,system,channel):
    if "_" not in col:raise ValueError("Unexpected processed column format")
    s=col.split("_")[0]
    if not s:raise ValueError("Empty service")
    return "frontend" if system=="OB" and channel.startswith("trace") and s=="frontendservice" else s
def summaries(data,system,anchor):
    by={};candidates=set()
    for channel in CHANNELS:
        d=data[channel];groups=defaultdict(list);total=defaultdict(int)
        if not d.empty:
            for col in d.columns:
                if col=="time":continue
                s=identity(col,system,channel);candidates.add(s);total[s]+=1
                v=pd.to_numeric(d[col],errors="coerce").to_numpy(dtype=float)
                a=v[(d.time.to_numpy()<anchor)&np.isfinite(v)];b=v[(d.time.to_numpy()>=anchor)&np.isfinite(v)]
                if not len(a) or not len(b):continue
                sd=float(np.std(a));mean=float(np.mean(a));ma=float(np.median(a));mb=float(np.median(b))
                z=float(np.max(np.abs(b-mean))/(sd if sd>0 else 1.0))
                shift=abs(mb-ma)/max(abs(ma),abs(mb),float(np.median(np.abs(a-ma))),1e-12)
                if not math.isfinite(z) or not math.isfinite(shift):raise ValueError("Nonfinite feature")
                groups[s].append((z,shift))
        by[channel]=(groups,total)
    rows=[]
    for s in sorted(candidates):
        f={}
        for ch,(groups,total) in by.items():
            vals=groups[s];f[ch]={"available":bool(vals),"valid_fraction":len(vals)/total[s] if total[s] else 0.0,
                "z_max":max((v[0] for v in vals),default=None),"z_mean":float(np.mean([v[0] for v in vals])) if vals else None,
                "shift_max":max((v[1] for v in vals),default=None)}
        rows.append({"service":s,"modalities":f})
    if not rows:raise ValueError("Empty candidate set")
    return rows
def simple_scores(rows):
    from bisect import bisect_left,bisect_right
    def channel(k):
        vals=[r["modalities"][k]["z_max"] for r in rows]
        if all(x is None for x in vals):return None
        good=sorted(x for x in vals if x is not None and x>0)
        return [0. if x is None or x<=0 else (bisect_left(good,x)+bisect_right(good,x)+1)/(2*len(rows)) for x in vals]
    def avg(ls):
        vs=[v for v in ls if v is not None]
        return [sum(x)/len(vs) for x in zip(*vs)] if vs else None
    m,l,t1,t2=[channel(k) for k in CHANNELS];t=avg([t1,t2])
    return {"M":m,"L":l,"T":t,"MLT_equal":avg([m,l,t])}
def score_rank(scores,k):
    if scores is None or k is None or scores[k]<=0:return None
    return sum(x>=scores[k] for x in scores)
def main(a):
    a.out.mkdir(parents=True,exist_ok=True)
    with verified(a.manifest,MANIFEST_SHA) as z:m=json.loads(z.read("mm01/manifest.json"))
    sample=select(m);idx=index();save(a.out/"frozen_cohort.json",sample)
    from RCAEval.e2e.torai import torai
    from RCAEval.e2e.baro import mmbaro
    signal.signal(signal.SIGALRM,timeout_handler)
    reader=RangeZip();prov=[];rows=[];features=[];labels=[]
    with zipfile.ZipFile(reader) as z:
        if len(z.namelist())>4000 or len(set(z.namelist()))!=len(z.namelist()):raise ValueError("Archive inventory")
        for s in sample:
            cid=s["case"];system=s["dataset"][-2:];ma=re.fullmatch(r"re2(ob|ss|tt)_([A-Za-z0-9.-]+)_([a-z]+)_([0-9]+)",cid)
            if not ma or ma[1].upper()!=system:raise ValueError("Case ID")
            root=str(idx.loc[cid,"root_cause_service"]);anchor=float(idx.loc[cid,"inject_time"])
            if root!=ma[2] or not anchor.is_integer():raise ValueError("Index identity")
            c={"case":cid,"system":system,"scenario":ma[2]+"_"+ma[3],"anchor":int(anchor)}
            row={"case":cid,"dataset":s["dataset"],"group_hash":s["group_hash"],"methods":{}}
            try:
                data=load_case(z,c,prov)
                fs=summaries(data,system,anchor);names=[r["service"] for r in fs];k=names.index(root) if root in names else None
                labels.append({"case":cid,"group_hash":s["group_hash"],"root":root})
                features.append({"case":cid,"features":fs})
                row.update({"candidates":len(names),"root_in_candidates":k is not None,"window_rows":{k:len(v) for k,v in data.items() if isinstance(v,pd.DataFrame)}})
                for method,scores in simple_scores(fs).items():
                    row["methods"][method]={"status":"OK","root_rank":score_rank(scores,k),"scores":scores}
                for method,fn in (("TORAI",torai),("MS_BARO",mmbaro)):
                    start=time.monotonic()
                    try:
                        np.random.seed(0);signal.alarm(120)
                        d={key:v.copy(deep=True) if isinstance(v,pd.DataFrame) else v for key,v in data.items()}
                        result=fn(d,anchor,dataset=("torai-" if method=="TORAI" else "mm-")+system.lower(),dk_select_useful=False,verbose=False)
                        ranks=coarse(result["ranks"],system)
                        row["methods"][method]={"status":"OK","root_rank":ranks.index(root)+1 if root in ranks else None,"ranks":ranks,
                            "outside_union":len(set(ranks)-set(names)),"seconds":time.monotonic()-start}
                    except Exception as e:row["methods"][method]={"status":"FAILED","type":type(e).__name__,"message":str(e)[:200]}
                    finally:signal.alarm(0)
            except Exception as e:row["input_error"]={"type":type(e).__name__,"message":str(e)[:200]}
            rows.append(row)
            for n,v in (("partial.json",rows),("features.json",features),("labels.json",labels),("selected_members.json",prov)):save(a.out/n,v)
            print(cid,{k:(v["status"],v.get("root_rank")) for k,v in row["methods"].items()},row.get("input_error",""),flush=True)
    e={"scope":"30 fixed train incidents distinct original groups; processed metrics/log counts/trace latency and errors, retrospective 120s each side. Not full text/graph model, not paper protocol or heldout SOTA result.","attempted":30,"feature_cases":len(features),"root_candidate_coverage":sum(r.get("root_in_candidates",False) for r in rows),"methods":{m:summarize(rows,m) for m in METHODS},"rows":rows,"range_bytes":reader.received,"range_requests":reader.requests,"heldout_telemetry_downloaded":0,"full_archive_md5_verified":False,"training":False,"scientific_gate":"HOLD"}
    save(a.out/"evidence.json",e);print(json.dumps({k:v for k,v in e.items() if k!="rows"},indent=2))
    return 0 if len(features)==30 and all(e["methods"][m]["executed"]==30 for m in METHODS) and e["root_candidate_coverage"]==30 else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--manifest",type=Path,required=True);p.add_argument("--out",type=Path,required=True);raise SystemExit(main(p.parse_args()))
