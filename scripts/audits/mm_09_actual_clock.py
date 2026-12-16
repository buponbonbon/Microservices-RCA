"""Prospective MM09A. Folder offset is a selection hypothesis, never a clock correction."""
import argparse,csv,hashlib,io,json,math,zipfile
from collections import Counter,defaultdict
from pathlib import Path,PurePosixPath
from urllib.error import HTTPError
from scripts.audits import mm_08_mendes_linkage as a6
from scripts.audits import mm_08_mendes_alignment as a7
from scripts.audits.mm_08_benchmark import metadata,save

META_DIGEST="9eb3f1568f6c5dba5ac82e07ab88dbf2e33d5a7c88ea7d97c131ecf2fd9f269a"
SUFFIXES=("latency_50","latency_90","cpu","diskio","error","mem","socket","workload")
PILOT={1,2,3,8,12}
def window(t):return t-127,t-67
def split(idx):return "train" if idx<=60 else "validation" if idx<=80 else "test"
def pick(times,a,b,blocked):
    active=[t for t in times if a<=window(t)[0] and window(t)[1]<=b]
    pre=[t for t in times if a-600<=window(t)[0] and window(t)[1]<=a and not any(a7.overlaps(*window(t),c,d) for c,d in blocked)]
    return max(pre,default=None),min(active,key=lambda t:(abs(sum(window(t))/2-(a+b)/2),t),default=None)
def service(key):
    for suffix in SUFFIXES:
        if key.endswith("_"+suffix):return key[:-len(suffix)-1]
    raise ValueError("Unknown metric suffix")
def check(raw,k,t):
    lo,hi=window(t);names=set();bad=0;duplicates=0;nonfinite=0;zero=0;rows=0;dual=0;dualbad=0;times=[]
    if k=="metrics.json":
        d=json.loads(raw);assert isinstance(d,dict) and d
        for key,seq in d.items():
            names.add(service(key));seen=set();values=[]
            for pair in seq:
                if not isinstance(pair,list) or len(pair)!=2:bad+=1;continue
                x,y=pair;x=a7.number(x);times.append(x);rows+=1
                duplicates+=x in seen;seen.add(x)
                try:values.append(a7.number(y))
                except (ValueError,TypeError):nonfinite+=1
            if seen!=set(range(lo,hi)):bad+=1
            zero+=bool(values) and len(values)==len(seq) and all(v==0 for v in values)
        extra=dict(metric_keys=len(d),constant_zero_keys=zero,invalid_grids=bad)
    else:
        reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")));seen=set()
        for r in reader:
            if None in r or any(v is None for v in r.values()):raise ValueError("ragged row")
            if k=="logs.csv":
                x=a7.number(r["timestamp_ms"])/1000;names.add(r["container_name"]);ident=(r["timestamp_ms"],r["container_name"],r["message"])
            else:
                x=a7.number(r["startTime"])/1e6;names.add(r["serviceName"]);ident=(r["traceID"],r["spanID"]);dual+=1;dualbad+=abs(a7.number(r["startTime"])/1000-a7.number(r["startTimeMillis"]))>1.01
            times.append(x);rows+=1;duplicates+=ident in seen;seen.add(ident)
        extra={}
    outside=sum(not lo<=x<hi for x in times)
    return dict(rows=rows,min=min(times,default=None),max=max(times,default=None),outside=outside,duplicates=duplicates,nonfinite=nonfinite,trace_pairs=dual,trace_disagreements=dualbad,service_count=len(names),pass_clock=bool(rows) and not (outside or duplicates or nonfinite or bad or dualbad),**extra),names
def main(out):
    out.mkdir(parents=True,exist_ok=True);r=dict(status="HOLD",benchmark_qualified=False,model_fits=0,raw_telemetry_exported=False,validation_test_telemetry_read=0,errors=[],pilot=[]);reader=None
    try:
        m=metadata(22942816);assert m["id"]==22942816 and m["access"]=="open" and m["license"]=="cc-by-4.0"
        f={v["name"]:v for v in m["files"]}
        assert all(f[n]["bytes"]==s and f[n]["checksum"]=="md5:"+h for n,(s,h) in {a6.NAME:a6.prev.ARCHIVES[a6.NAME],**a6.FILES}.items())
        for n in ("README.md","SHA256SUMS.txt"):
            assert hashlib.sha256(a6.acquire(n,*a6.FILES[n])).hexdigest()==a6.EXPECTED[n]
        reader=a6.Reader("https://zenodo.org/records/22942816/files/"+a6.NAME+"?download=1",a6.prev.ARCHIVES[a6.NAME][0])
        with zipfile.ZipFile(reader) as z:
            assert a6.prev.inventory(z)["directory_safety_pass"]
            groups=defaultdict(dict);meta=[]
            for i in z.infolist():
                if i.is_dir():continue
                match=a6.SNAP.fullmatch(i.filename)
                if match:groups[int(match[1])][match[2]]=i
                else:meta.append(i)
            assert len(meta)==103 and all(i.file_size<=256000 for i in meta) and sum(i.file_size for i in meta)<=4000000
            times=sorted(t for t,x in groups.items() if set(x)==a6.REQUIRED);assert len(times)==2422
            labels=[];excluded=[];hashes=[]
            for i in sorted(meta,key=lambda x:x.filename):
                try:raw,v=a6.read(z,i,256000)
                except HTTPError:raw,v=a6.read(z,i,256000)
                hashes.append((v["path"],v["sha256"]))
                n=PurePosixPath(i.filename).name
                if a7.PAT.fullmatch(n):labels.append(json.loads(raw))
                elif n=="excluded_windows.jsonl":excluded=[json.loads(l) for l in raw.splitlines() if l.strip()]
            digest=hashlib.sha256(json.dumps(sorted(hashes),separators=(",",":")).encode()).hexdigest();r["metadata_digest"]=digest
            assert digest==META_DIGEST and len(labels)==100
            labels.sort(key=lambda d:int(d["index"]));assert [int(d["index"]) for d in labels]==list(range(1,101))
            assert all(a7.interval(x,"fault")[1]<=a7.interval(y,"fault")[0] for x,y in zip(labels,labels[1:]))
            blocked=[]
            for d in labels:
                blocked.extend([a7.interval(d,p) for p in ("fault","failure","recovery")])
                blocked.append((a7.number(d["exclude_start_unix"]),a7.number(d["exclude_end_unix"])))
            blocked.extend((a7.number(d["start_unix"]),a7.number(d["end_unix"])) for d in excluded)
            assert all(a<b for a,b in blocked)
            manifest=[]
            for d in labels:
                idx=int(d["index"]);a,b=a7.interval(d,"fault");pre,active=pick(times,a,b,blocked)
                manifest.append(dict(index=idx,partition=split(idx),root=d["service"],pre=pre,active=active,fault_start=a,fault_end=b))
            # Preserve every planned row, reject shared telemetry windows without reassignment.
            used=Counter(t for d in manifest for t in (d["pre"],d["active"]) if t is not None)
            for d in manifest:
                d["supported_plan"]=d["pre"] is not None and d["active"] is not None and all(used[t]==1 for t in (d["pre"],d["active"]))
            save(out/"manifest.json",manifest)
            r["manifest_sha256"]=hashlib.sha256((out/"manifest.json").read_bytes()).hexdigest()
            r["partition_counts"]={p:dict(Counter(d["root"] for d in manifest if d["partition"]==p)) for p in ("train","validation","test")}
            r["supported_counts"]={p:sum(d["supported_plan"] for d in manifest if d["partition"]==p) for p in ("train","validation","test")}
            r["shared_snapshot_count"]=sum(n>1 for n in used.values())
            planned=[d for d in manifest if d["index"] in PILOT];assert len(planned)==5 and all(d["partition"]=="train" for d in planned)
            items=[]
            for d in planned:
                if not d["supported_plan"]:continue
                for phase in ("pre","active"):
                    for k in ("metrics.json","logs.csv","traces.csv"):items.append((d,phase,k,groups[d[phase]][k]))
            assert len(items)<=30 and sum(i.file_size for *_,i in items)<=65_000_000 and all(i.file_size<=5_000_000 for *_,i in items)
            for d in planned:
                result=dict(index=d["index"],supported_plan=d["supported_plan"],phases={},passed=False)
                if d["supported_plan"]:
                    for phase in ("pre","active"):
                        t=d[phase];mod={};union=set()
                        for k in ("metrics.json","logs.csv","traces.csv"):
                            try:
                                raw,v=a6.read(z,groups[t][k],5_000_000);stats,names=check(raw,k,t);union.update(names);mod[k]={**v,**stats,"root_exact":d["root"] in names}
                            except Exception as exc:
                                r["errors"].append(dict(index=d["index"],phase=phase,modality=k,error=type(exc).__name__+" "+str(exc)[:100]));mod[k]=dict(pass_clock=False)
                        result["phases"][phase]=dict(snapshot=t,modalities=mod,root_in_union=d["root"] in union,passed=all(v["pass_clock"] for v in mod.values()) and d["root"] in union)
                    result["passed"]=all(v["passed"] for v in result["phases"].values()) and len(result["phases"])==2
                r["pilot"].append(result);save(out/"result.json",r)
            r["pilot_pass_count"]=sum(d["passed"] for d in r["pilot"])
            r["status"]="PILOT_PASS_REVIEW" if r["pilot_pass_count"]==5 and not r["errors"] else "ALIGNMENT_HOLD"
    except Exception as exc:r["errors"].append(dict(error=type(exc).__name__+" "+str(exc)[:180]))
    if reader:r.update(range_bytes=reader.received,range_requests=reader.requests)
    save(out/"result.json",r);print(json.dumps(r,indent=2,allow_nan=False));return 0 if "pilot_pass_count" in r else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);raise SystemExit(main(p.parse_args().out))
