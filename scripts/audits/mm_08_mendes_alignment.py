"""A7 bounded prospective oracle/clock pilot; never score or fit."""
import argparse,csv,hashlib,io,json,math,re,zipfile
from collections import Counter,defaultdict
from datetime import datetime,timezone
from pathlib import Path,PurePosixPath
from urllib.error import HTTPError
from scripts.audits import mm_08_mendes_linkage as a6
from scripts.audits.mm_08_benchmark import metadata,save

SERVICES={"ts-auth-service","ts-order-service","ts-route-service","ts-train-service","ts-travel-service"}
PAT=re.compile(r"sla_failure_(\d+)_([\w-]+)_r(\d+)\.json")
def number(x):
    v=float(x)
    if not math.isfinite(v):raise ValueError("nonfinite")
    return v
def interval(d,p):
    a,b=number(d[p+"_start_unix"]),number(d[p+"_end_unix"])
    if not 1e9<a<b<2e9:raise ValueError("interval")
    return a,b
def utc(x):
    d=datetime.fromisoformat(x.replace("Z","+00:00"))
    if d.tzinfo is None:d=d.replace(tzinfo=timezone.utc)
    return d.timestamp()
def overlaps(a,b,c,d):return a<d and c<b
def identity(d):return d["service"],int(d["rep"])
def pick(times,a,b,blocked):
    active=[t for t in times if a<=t-60 and t+60<=b]
    pre=[t for t in times if a-600<=t-60 and t+60<=a and not any(overlaps(t-60,t+60,c,d) for c,d in blocked)]
    return (max(pre) if pre else None,min(active,key=lambda t:(abs(t-(a+b)/2),t)) if active else None)
def clock(values,t):
    good=[];bad=0
    for x in values:
        try:
            v=number(x)
            if not 1e9<v<2e9:raise ValueError("epoch")
            good.append(v)
        except (ValueError,TypeError,OverflowError):bad+=1
    return dict(valid=len(good),invalid=bad,min=min(good,default=None),max=max(good,default=None),before=sum(t-60<=v<t for v in good),after=sum(t<=v<t+60 for v in good))
def telemetry(raw,k,t,root):
    if k=="metrics.json":
        d=json.loads(raw);assert isinstance(d,dict)
        clocks=[];finite=0;invalid=0;dups=0;names=set()
        for key,seq in d.items():
            if "_" not in key or not isinstance(seq,list):raise ValueError("metric schema")
            names.add(key.rsplit("_",1)[0]);seen=set()
            for item in seq:
                if not isinstance(item,list) or len(item)!=2:invalid+=1;continue
                clocks.append(item[0])
                try:
                    q=number(item[0]);dups+=q in seen;seen.add(q)
                    number(item[1]);finite+=1
                except (ValueError,TypeError,OverflowError):invalid+=1
        return dict(clock=clock(clocks,t),keys=len(d),service_count=len(names),root_exact=root in names,finite_pairs=finite,invalid_pairs=invalid,duplicate_key_timestamps=dups)
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")));clocks=[];names=set();seen=set();dups=0;bad_dual=0;checked=0
    for row in reader:
        if None in row or any(v is None for v in row.values()):raise ValueError("ragged csv")
        if k=="logs.csv":
            names.add(row["container_name"]);v=row["timestamp_ms"];key=(v,row["container_name"],row["message"]);scale=1000
        else:
            names.add(row["serviceName"]);v=row["startTime"];key=(row["traceID"],row["spanID"]);scale=1_000_000
            try:
                delta=abs(number(v)/1000-number(row["startTimeMillis"]));checked+=1;bad_dual+=delta>1.01
            except (ValueError,TypeError):bad_dual+=1
        dups+=key in seen;seen.add(key)
        try:clocks.append(number(v)/scale)
        except (ValueError,TypeError):clocks.append(None)
    return dict(clock=clock(clocks,t),rows=len(clocks),service_count=len(names),root_exact=root in names,root_prefix_candidates=sum(n.startswith(root+"-") for n in names),duplicate_rows_or_span_ids=dups,trace_clock_pairs=checked,trace_clock_disagreements=bad_dual)
def main(out):
    out.mkdir(parents=True,exist_ok=True);r=dict(status="HOLD",benchmark_qualified=False,model_fits=0,raw_telemetry_exported=False,read_errors=[],samples=[]);reader=None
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
            times=sorted(t for t,x in groups.items() if set(x)==a6.REQUIRED);r["snapshot_count"]=len(times)
            labels=[];hashes=[];schedule=None;excluded=None;marker=None;issues=Counter()
            for i in sorted(meta,key=lambda x:x.filename):
                try:
                    try:raw,v=a6.read(z,i,256000)
                    except HTTPError:raw,v=a6.read(z,i,256000)
                    hashes.append(v);name=PurePosixPath(i.filename).name
                    if name=="excluded_windows.jsonl":excluded=[json.loads(l) for l in raw.splitlines() if l.strip()]
                    elif name=="schedule.json":schedule=json.loads(raw)
                    elif name=="run_start_marker.json":marker=json.loads(raw)
                    else:
                        d=json.loads(raw);match=PAT.fullmatch(name)
                        if not match:raise ValueError("unknown metadata name")
                        a,b=interval(d,"fault");fa,fb=interval(d,"failure");ra,rb=interval(d,"recovery")
                        s,rep=identity(d);idx=int(d["index"])
                        issues["identity"]+= (idx,s,rep)!=(int(match[1]),match[2],int(match[3]))
                        issues["type"]+=d["failure_type"]!="failure" or d["fault_type"]!="failure"
                        issues["recovery_order"]+=ra<b or ra<fb
                        issues["fault_failure_difference"]+=(a,b)!=(fa,fb)
                        for pref in ("fault","failure","recovery"):
                            for edge in ("start","end"):
                                field=pref+"_"+edge
                                issues["utc_mismatch"]+=abs(utc(d[field+"_utc"])-number(d[field+"_unix"]))>1.01
                        labels.append(d)
                except Exception as exc:r["read_errors"].append(dict(path=i.filename,error=type(exc).__name__+" "+str(exc)[:100]))
                r["metadata_hashes"]=hashes;save(out/"alignment.json",r)
            r["metadata_read"]=len(hashes);r["label_count"]=len(labels)
            expected=Counter((s,i) for s in SERVICES for i in range(1,21))
            actual=Counter(identity(d) for d in labels)
            issues["service_rep_mismatch"]+=actual!=expected
            issues["index_mismatch"]+=sorted(int(d["index"]) for d in labels)!=list(range(1,101))
            issues["id_duplicate"]+=len(labels)-len({d["injection_id"] for d in labels})
            issues["schedule_mismatch"]+=not isinstance(schedule,list) or Counter(identity(d) for d in schedule)!=expected
            if isinstance(schedule,list):issues["schedule_type"]+=sum(d.get("failure_type")!="failure" for d in schedule)
            ordered=sorted(interval(d,"fault") for d in labels)
            issues["fault_overlap"]+=sum(b>c for (a,b),(c,e) in zip(ordered,ordered[1:]))
            blocked=[]
            for d in labels:
                blocked.extend([interval(d,"fault"),interval(d,"failure"),interval(d,"recovery")])
                a,b=number(d["exclude_start_unix"]),number(d["exclude_end_unix"])
                if a<b:blocked.append((a,b))
                else:issues["invalid_label_exclusion"]+=1
            if isinstance(excluded,list):
                for d in excluded:
                    a,b=number(d["start_unix"]),number(d["end_unix"])
                    if a<b:blocked.append((a,b))
                    else:issues["invalid_excluded_window"]+=1
                    for edge in ("start","end"):
                        if edge+"_utc" in d:issues["utc_mismatch"]+=abs(utc(d[edge+"_utc"])-number(d[edge+"_unix"]))>1.01
            else:issues["missing_excluded_windows"]+=1
            if not isinstance(marker,dict):issues["missing_marker"]+=1
            else:issues["utc_mismatch"]+=abs(utc(marker["start_utc"])-number(marker["start_unix"]))>1.01
            r["issues"]=dict(issues);r["oracle_structure_pass"]=len(labels)==100 and not r["read_errors"] and not any(issues.values())
            if r["oracle_structure_pass"]:
                planned=[]
                for s in sorted(SERVICES):
                    d=min((d for d in labels if d["service"]==s),key=lambda d:int(d["index"]))
                    a,b=interval(d,"fault");pre,active=pick(times,a,b,blocked)
                    planned.append(dict(service=s,index=d["index"],pre=pre,active=active))
                r["plan"]=planned;items=[]
                for d in planned:
                    for phase in ("pre","active"):
                        t=d[phase]
                        if t is None:continue
                        for k in ("metrics.json","logs.csv","traces.csv"):items.append((d,phase,t,k,groups[t][k]))
                assert len(items)<=30 and sum(i.file_size for *_,i in items)<=50_000_000 and all(i.file_size<=5_000_000 for *_,i in items)
                for d,phase,t,k,i in items:
                    try:
                        raw,v=a6.read(z,i,5_000_000)
                        r["samples"].append(dict(index=d["index"],phase=phase,snapshot=t,modality=k,**v,**telemetry(raw,k,t,d["service"])))
                    except Exception as exc:r["read_errors"].append(dict(path=i.filename,error=type(exc).__name__+" "+str(exc)[:100]))
                    save(out/"alignment.json",r)
            r["status"]="ALIGNMENT_REVIEW" if r["oracle_structure_pass"] else "ORACLE_HOLD"
    except Exception as exc:r["error"]=type(exc).__name__+" "+str(exc)[:180]
    if reader:r.update(range_bytes=reader.received,range_requests=reader.requests)
    save(out/"alignment.json",r);print(json.dumps({k:v for k,v in r.items() if k!="metadata_hashes"},indent=2,allow_nan=False))
    return 0 if "oracle_structure_pass" in r else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);raise SystemExit(main(p.parse_args().out))
