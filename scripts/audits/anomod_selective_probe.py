"""Selective AnoMod archive feasibility. No decompression of coverage or API data."""
import argparse,csv,hashlib,json,re,zipfile
from pathlib import Path,PurePosixPath
from collections import Counter,defaultdict
from scripts.audits import anomod_archive_probe as original
from scripts.audits.anomod_directory_diagnostic import inspect_directory,SHA
MODS={"metric_data":"M","log_data":"L","trace_data":"T"}
SUITES={"SN_data","TT_data"}
CAP=1_000_000_000
MEMBER=128_000_000
META_CAP=16_000_000
META_MEMBER=256_000
ALLOWED={".csv",".json",".jsonl",".log",".txt",".xml"}
META=re.compile(r"manifest|inject|fault|chaos|summary|metadata|readme|experiment|available_services",re.I)
KEY=re.compile(r"^[A-Za-z_][A-Za-z0-9_ .():/-]{0,100}$")
ORACLE=re.compile(r"inject|fault|chaos|target|root.?cause|start|end|timestamp|run.?id|experiment",re.I)

def classify(i):
    p=PurePosixPath(i.filename);q=p.parts
    if i.is_dir() or len(q)<2 or q[0] not in SUITES or any(x.startswith(".") for x in q):return None
    if len(q)>=3 and q[1] in MODS and p.suffix.lower() in ALLOWED:
        return (q[0],MODS[q[1]],q[2] if len(q)>3 else None)
    if len(q)==2 and META.search(p.name) and p.suffix.lower() in (".json",".txt",".md",".csv",".yaml",".yml"):
        return (q[0],"META",None)
    return None

def run_key(s,m,r):
    if r is None:return None
    if s=="TT_data":return r
    word={"M":"metrics","L":"logs","T":"traces"}[m]
    # Only normalize documented suffix with an explicit date/time.
    return re.sub(r"_"+word+r"_(?:\d{8}T?\d{6}Z?|\d{8}_\d{6}|\d{4}-\d{2}-\d{2}T\d{2}[-:]\d{2}[-:]\d{2}Z?)$","",r,flags=re.I)

def read_member(z,i,meta):
    h=hashlib.sha256();n=0;prefix=b"";parts=[] if meta else None
    with z.open(i) as f:
        while True:
            b=f.read(1024*1024)
            if not b:break
            n+=len(b)
            if n>i.file_size or n>MEMBER:raise ValueError("Inflated size exceeded")
            h.update(b)
            if len(prefix)<16384:prefix+=(b[:16384-len(prefix)])
            if meta:parts.append(b)
    if n!=i.file_size:raise ValueError("Size mismatch")
    result={"bytes":n,"sha256":h.hexdigest(),"crc_verified":True}
    ext=PurePosixPath(i.filename).suffix.lower()
    if ext==".csv":
        line=prefix.splitlines()[0].decode("utf-8",errors="replace") if prefix else ""
        row=next(csv.reader([line]),[])
        if row and all(KEY.fullmatch(v.strip()) for v in row[:80]):result["header_columns"]=row[:80]
    elif ext in (".json",".jsonl"):
        try:
            d=json.loads(b"".join(parts) if meta and ext==".json" else prefix.splitlines()[0])
            if isinstance(d,list):d=d[0] if d else {}
            if isinstance(d,dict):result["keys"]=sorted(k for k in d if KEY.fullmatch(k))[:80]
        except (ValueError,IndexError,UnicodeDecodeError):pass
    if meta:
        # Export field names only; no values, messages or raw metadata.
        t=b"".join(parts).decode("utf-8",errors="replace")
        fields=set()
        for line in t.splitlines():
            match=re.match(r'^\s*["\- ]*([A-Za-z_][A-Za-z0-9_ .()-]{0,80})[" ]*[:=]',line)
            if match and ORACLE.search(match[1]):fields.add(match[1])
        result["oracle_field_names"]=sorted(fields)[:80]
    return result

def audit(path):
    with zipfile.ZipFile(path) as z:
        d=inspect_directory(z)
        if not all(d["checks"][k] for k in ("count","unique","safe")):raise ValueError("Directory safety failure")
        if d["member_count"]!=44291 or d["uncompressed_bytes"]!=3076340723:raise ValueError("Inventory mismatch")
        selected=[];excluded=Counter();runs=defaultdict(set);normalized=defaultdict(set)
        for i in z.infolist():
            c=classify(i)
            if not c:
                if not i.is_dir():excluded["/".join(PurePosixPath(i.filename).parts[:2])]+=1
                continue
            selected.append((i,c))
            s,m,r=c
            if m in ("M","L","T") and r:
                runs[(s,m)].add(r)
                normalized[(s,m)].add(run_key(s,m,r))
        telemetry=[(i,c) for i,c in selected if c[1]!="META"]
        if len(telemetry)>1200:raise ValueError("Selected count cap")
        total=sum(i.file_size for i,_ in selected)
        full=total<=CAP and all(i.file_size<=MEMBER for i,_ in selected)
        meta=[];metabytes=0
        for i,c in sorted(selected,key=lambda x:x[0].filename):
            if META.search(PurePosixPath(i.filename).name) and i.file_size<=META_MEMBER and i.file_size+metabytes<=META_CAP:
                meta.append(i.filename);metabytes+=i.file_size
        meta=set(meta)
        chosen={i.filename for i,c in selected if i.filename in meta}
        if full:chosen.update(i.filename for i,c in selected)
        else:
            seen=set()
            for i,c in sorted(telemetry,key=lambda x:x[0].filename):
                key=c[:2]
                if key not in seen and 0<i.file_size<=MEMBER and not META.search(PurePosixPath(i.filename).name):
                    chosen.add(i.filename);seen.add(key)
        if sum(i.file_size for i,c in selected if i.filename in chosen)>CAP:raise ValueError("Read cap")
        results=[];errors=[]
        for i,c in sorted(selected,key=lambda x:x[0].filename):
            if i.filename not in chosen:continue
            try:
                v=read_member(z,i,i.filename in meta)
                results.append(dict(path=i.filename,suite=c[0],modality=c[1],metadata=i.filename in meta,**v))
            except Exception as e:errors.append(dict(path=i.filename,error=type(e).__name__))
        pairing={}
        for s in sorted(SUITES):
            a=[runs[s,m] for m in "MLT"];b=[normalized[s,m] for m in "MLT"]
            pairing[s]={"run_folder_counts":dict(zip("MLT",map(len,a))),"exact_three_way":sorted(set.intersection(*a)),"normalized_three_way_candidates":sorted(set.intersection(*b)),"normalization_collision_counts":{m:len(x)-len(y) for m,x,y in zip("MLT",a,b)}}
        return {"directory":d,"selected_counts":dict(Counter(c[0]+":"+c[1] for i,c in selected)),"declared_selected_bytes":total,"full_selected_scope_within_caps":full,"excluded_counts":dict(excluded),"read_members":len(results),"read_bytes":sum(x["bytes"] for x in results),"metadata_bytes":metabytes,"read_errors":errors,"pairing":pairing,"members":results,"explicit_oracle_verified":False,"eligibility":"REVIEW: names/schema/CRC are not verified injection labels or aligned episodes","raw_exported":False,"model_evaluation":False}

def main(out,cache):
    out.mkdir(parents=True,exist_ok=True);cache.mkdir(parents=True,exist_ok=True)
    r={"scope":"selected telemetry and metadata; no coverage or API content","status":"HOLD"}
    try:
        p=cache/"AnoMod.zip";r["archive"]=original.obtain(p)
        if r["archive"]["sha256"]!=SHA:raise ValueError("Pinned archive changed")
        original.save(out/"selective.json",r)
        r["audit"]=audit(p)
        r["status"]="SCHEMA_REVIEW" if not r["audit"]["read_errors"] else "HOLD"
    except Exception as e:r["error"]=type(e).__name__+" "+str(e)[:200]
    original.save(out/"selective.json",r)
    a=r.get("audit",{})
    print(json.dumps({**r,"audit":{k:v for k,v in a.items() if k!="members"}},indent=2,allow_nan=False))
    return 0 if a else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);p.add_argument("cache",type=Path);a=p.parse_args();raise SystemExit(main(a.out,a.cache))
