"""MM-02B: execute pinned upstream TORAI and mmbaro on six matched train cases.
Selective ZIP range reads; no whole archive fetch, no held-out member extraction.
"""
import argparse
import hashlib
import io
import json
import math
import re
import signal
import time
import zipfile
from pathlib import Path, PurePosixPath
from urllib.request import Request, urlopen
import pandas as pd
import numpy as np

URL="https://ndownloader.figshare.com/files/63402423"
SIZE=91262227
PUBLISHER_MD5="c92a42bedf7cac33764d0e7fb42544c5"
MANIFEST_SHA="424bd9925b4c577e4b3cae7c535375cef03a4badf46b7bc96be4d55d68c1b3a0"
FEATURE_SHA="214dff27dcb36da5a971c058fe5f9651e13726e6405d5e7b0c4dcbfd8775219d"
CAP=20_000_000
METHODS=("TORAI","MS_BARO")

def sha(b): return hashlib.sha256(b).hexdigest()
def save(p,obj): p.write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")

class RangeZip:
    """Seekable exact range reader; fail closed if server ignores Range."""
    def __init__(self,url=URL,size=SIZE):
        self.url=url;self.size=size;self.pos=0;self.received=0;self.requests=0
    def tell(self):return self.pos
    def seekable(self):return True
    def seek(self,off,whence=0):
        if whence==0:p=off
        elif whence==1:p=self.pos+off
        elif whence==2:p=self.size+off
        else:raise ValueError("seek")
        if p<0:raise ValueError("negative seek")
        self.pos=p;return p
    def read(self,n=-1):
        n=min(self.size-self.pos,n if n>=0 else self.size-self.pos)
        if n<=0:return b""
        if n>CAP or self.received+n>CAP:raise ValueError("Range read cap")
        end=self.pos+n-1
        request=Request(self.url,headers={"Range":f"bytes={self.pos}-{end}","Accept-Encoding":"identity","User-Agent":"MM02B-selected-research"})
        with urlopen(request,timeout=35) as r:
            if r.status!=206 or r.headers.get("Content-Range")!=f"bytes {self.pos}-{end}/{self.size}":
                raise ValueError("Exact HTTP Range unavailable; no full ZIP fallback")
            data=r.read(n+1)
        if len(data)!=n:raise ValueError("Range length mismatch")
        self.pos+=n;self.received+=n;self.requests+=1
        return data

def verified(p,expected):
    if sha(p.read_bytes())!=expected:raise ValueError("Input archive hash")
    z=zipfile.ZipFile(p)
    if z.testzip() is not None:raise ValueError("Input archive CRC")
    return z

def load_sample(manifest,features):
    with verified(manifest,MANIFEST_SHA) as z:
        m=json.loads(z.read("mm01/manifest.json"))
        audit=json.loads(z.read("mm01/full_window_audit.json"))
    with verified(features,FEATURE_SHA) as z:
        fs=json.loads(z.read("mm01b/feature_rows.json"))
    split={r["case"]:r["split"] for r in m["split_manifest"]}
    expected={r["case"] for r in m["sample"]}
    if len(expected)!=6 or expected!={r["case"] for r in audit} or expected!={r["case"] for r in fs} or any(split[c]!="train" for c in expected):raise ValueError("Not exact train sample")
    # Root labels not used by model. Derive scenario key only for official data lookup.
    out=[]
    for a in audit:
        c=a["case"]
        ma=re.fullmatch(r"re2(ob|ss|tt)_([A-Za-z0-9.-]+)_([a-z]+)_([0-9]+)",c)
        if not ma or a["dataset"]!="RE2-"+ma[1].upper():raise ValueError("Case identity")
        out.append({"case":c,"system":ma[1].upper(),"scenario":ma[2]+"_"+ma[3],"root":ma[2],"anchor":int(a["anchor"]),
                    "prior_candidates":[r["service"] for f in fs if f["case"]==c for r in f["features"]]})
    return out

def read_member(z,name,provenance,cap=8_000_000):
    i=z.getinfo(name)
    if i.is_dir() or i.file_size>cap or i.flag_bits&1:raise ValueError("Unsupported ZIP member")
    data=z.read(i) # zipfile verifies CRC, never extracts paths
    provenance.append({"name":name,"bytes":len(data),"sha256":sha(data),"crc32":format(i.CRC,"08x")})
    return data

def match_case(z,c,prov):
    candidates=[]
    for i in z.infolist():
        p=PurePosixPath(i.filename).parts
        if len(p)>=4 and p[-4:][:2]==("torai-"+c["system"],c["scenario"]) and re.fullmatch(r"[0-9]+",p[-2]) and p[-1]=="inject_time.txt":
            candidates.append(i.filename)
    if not 1<=len(candidates)<=3:raise ValueError("Unexpected scenario directory count "+str(len(candidates)))
    matching=[]
    for name in candidates:
        raw=read_member(z,name,prov,256).decode().strip()
        if int(raw)==c["anchor"]:matching.append(name.rsplit("/",1)[0])
    if len(matching)!=1:raise ValueError("No unique same-anchor processed case")
    return matching[0]

def cut(d,anchor,metric=False):
    if "time" not in d or not d.columns.is_unique:raise ValueError("Time schema")
    t=pd.to_numeric(d.time,errors="coerce")
    if not np.isfinite(t).all() or not t.is_monotonic_increasing:raise ValueError("Invalid time")
    x=d[(t>=anchor-120)&(t<anchor+120)].copy()
    x["time"]=pd.to_numeric(x.time)
    if not (x.time<anchor).any() or not (x.time>=anchor).any():raise ValueError("Empty window side")
    if metric:x=x.replace([np.inf,-np.inf],np.nan).ffill().fillna(0)
    return x.reset_index(drop=True)

def load_case(z,c,prov):
    prefix=match_case(z,c,prov)
    def read(name):return pd.read_csv(io.BytesIO(read_member(z,prefix+"/"+name,prov)))
    metric=read("simple_metrics.csv")
    metric=metric.loc[:,~metric.columns.str.endswith("_latency-50")]
    if c["system"]=="TT":
        metric=metric.loc[:,[x for x in metric if x=="time" or x.startswith("ts-")]]
    m=cut(metric,c["anchor"],True);l=cut(read("logts.csv"),c["anchor"])
    te=pd.DataFrame();tl=pd.DataFrame()
    if c["system"]!="SS":
        te=cut(read("tracets_err.csv"),c["anchor"]);tl=cut(read("tracets_lat.csv"),c["anchor"])
    # The unused mmbaro keys are required by its interface; no alternate signals.
    return {"metric":m,"logts":l,"tracets_err":te,"tracets_lat":tl,
            "logs":None,"traces":None,"cluster_info":None}

def coarse(ranks,system):
    out=[]
    if not isinstance(ranks,list) or not ranks:raise ValueError("Empty official ranks")
    for r in ranks:
        if not isinstance(r,str):raise ValueError("Non-string rank")
        s=r.split("_")[0]
        if system=="OB" and s=="frontendservice":s="frontend"
        if s and s not in out:out.append(s)
    return out

def summarize(rows,method):
    rr=[r["methods"].get(method,{}) for r in rows];n=len(rr)
    ranks=[r.get("root_rank") for r in rr]
    return {"n":n,"executed":sum(r.get("status")=="OK" for r in rr),
            "ac1":sum(k==1 for k in ranks)/n,"ac3":sum(k is not None and k<=3 for k in ranks)/n,
            "mrr":sum(1/k if k else 0 for k in ranks)/n,
            "failed_or_absent":sum(k is None for k in ranks)}

def timeout_handler(sig,frame):raise TimeoutError("Per-method time cap")

def main(a):
    a.out.mkdir(parents=True,exist_ok=True)
    sample=load_sample(a.manifest,a.features)
    # Check installed official source; workflow verifies Git HEAD and patch hashes.
    from RCAEval.e2e.torai import torai
    from RCAEval.e2e.baro import mmbaro
    signal.signal(signal.SIGALRM,timeout_handler)
    reader=RangeZip();prov=[];rows=[]
    with zipfile.ZipFile(reader) as z:
        if len(z.infolist())>4000 or len(z.namelist())!=len(set(z.namelist())):raise ValueError("Unexpected ZIP inventory")
        for c in sample:
            row={"case":c["case"],"system":c["system"],"methods":{}}
            try:
                data=load_case(z,c,prov)
                row["window_rows"]={k:len(v) for k,v in data.items() if isinstance(v,pd.DataFrame)}
                for name,func in (("TORAI",torai),("MS_BARO",mmbaro)):
                    t=time.monotonic()
                    try:
                        np.random.seed(0);signal.alarm(120)
                        d={k:v.copy(deep=True) if isinstance(v,pd.DataFrame) else v for k,v in data.items()}
                        dataset=("torai-" if name=="TORAI" else "mm-")+c["system"].lower()
                        result=func(d,c["anchor"],dataset=dataset,dk_select_useful=False,verbose=False)
                        ranks=coarse(result["ranks"],c["system"])
                        k=ranks.index(c["root"])+1 if c["root"] in ranks else None
                        row["methods"][name]={"status":"OK","root_rank":k,"ranks":ranks,
                            "ranked_count":len(ranks),"outside_prior_candidates":len(set(ranks)-set(c["prior_candidates"])),"seconds":time.monotonic()-t}
                    except Exception as e:row["methods"][name]={"status":"FAILED","type":type(e).__name__,"message":str(e)[:250],"seconds":time.monotonic()-t}
                    finally:signal.alarm(0)
            except Exception as e:row["input_error"]={"type":type(e).__name__,"message":str(e)[:250]}
            rows.append(row);save(a.out/"partial.json",rows);save(a.out/"selected_member_hashes.json",prov)
            print(c["case"],{m:(v["status"],v.get("root_rank")) for m,v in row["methods"].items()},row.get("input_error",""),flush=True)
    e={"scope":"six train cases, same case and injection anchor, 120s each side; upstream functions unmodified with processed source inputs; source-specific preprocessing and ranked sets may differ from MM02A; not paper reproduction at 300s each side or fair final SOTA comparison",
       "methods":{m:summarize(rows,m) for m in METHODS},"rows":rows,"archive_metadata":{"size":SIZE,"publisher_md5":PUBLISHER_MD5,"full_archive_md5_verified":False,"range_bytes":reader.received,"range_requests":reader.requests,"selected_member_crc_verified":True},
       "heldout_members_extracted":0,"new_training":False,"scientific_gate":"HOLD"}
    save(a.out/"evidence.json",e);print(json.dumps(e,indent=2,allow_nan=False))
    # Technical status requires actual successful upstream executions, retain partial failure evidence.
    return 0 if all(e["methods"][m]["executed"]==6 for m in METHODS) else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--manifest",type=Path,required=True);p.add_argument("--features",type=Path,required=True);p.add_argument("--out",type=Path,required=True);raise SystemExit(main(p.parse_args()))
