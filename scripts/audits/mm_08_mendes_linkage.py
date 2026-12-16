"""MM08-A6: failure-campaign metadata and three fixed snapshot schema probes."""
import argparse,csv,hashlib,io,json,re,zipfile
from collections import Counter,defaultdict
from pathlib import Path,PurePosixPath
from scripts.audits import mm_08_mendes_range as prev
from scripts.audits.mm_08_mendes_oracle import acquire,FILES,audit,ZIP
from scripts.audits.mm_08_benchmark import metadata,save
NAME="tt_train_ticket_failures.zip"
EXPECTED={"README.md":"1e4e6c392de20d5366537240e117162a4de4f3dad3d60d3d5c26bc254c01bf27","SHA256SUMS.txt":"595718f2b127f274ca7b6e31a83f9b25c562866d95cf7b8c7833ce8fc3dcbd63",ZIP:"d4158432cb0f427bbc9492eaf2000306dd01ec3cb597a65bbf97bfd4cb606b51"}
SNAP=re.compile(r"^tt_dataset/dataset_fp/(\d{10})/(metrics\.json|logs\.csv|traces\.csv|events\.csv)$")
REQUIRED={"metrics.json","logs.csv","traces.csv","events.csv"}
META=re.compile(r"inject|fault|failure|schedule|label|metadata|summary|(?:^|/)log",re.I)
FIELD=re.compile(r"^[A-Za-z_][A-Za-z0-9_. ()/-]{0,100}$")
class Reader(prev.Reader):
    # Use the same exact-range implementation, change only bounded A6 budget.
    def read(self,n=-1):
        n=min(self.size-self.pos,n if n>=0 else self.size-self.pos)
        if n<=0:return b""
        if self.received+n>20_000_000 or self.requests>=550:raise ValueError("A6 range budget")
        end=self.pos+n-1;self.requests+=1
        with prev.urlopen(prev.Request(self.url,headers={"Range":f"bytes={self.pos}-{end}","Accept-Encoding":"identity","User-Agent":"MM08-A6"}),timeout=30) as r:
            if r.status!=206 or r.headers.get("Content-Range")!=f"bytes {self.pos}-{end}/{self.size}":raise ValueError("Exact range unsupported")
            b=r.read(n+1)
        if len(b)!=n:raise ValueError("Range length")
        self.received+=n;self.pos+=n;return b
def read(z,i,cap):
    if i.file_size>cap:raise ValueError("Member cap")
    b=z.read(i)
    if len(b)!=i.file_size:raise ValueError("Member size")
    return b,dict(path=i.filename,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),crc_verified=True)
def dicts(d,depth=0):
    if depth>4:return
    if isinstance(d,dict):
        yield d
        for v in d.values():
            if isinstance(v,(dict,list)):yield from dicts(v,depth+1)
    elif isinstance(d,list):
        for v in d:yield from dicts(v,depth+1)
def safe_keys(d):
    return sorted(k for k in d if isinstance(k,str) and FIELD.fullmatch(k))[:100]
def inspect_meta(b,name):
    ext=PurePosixPath(name).suffix.lower()
    rec={"keys":[],"explicit_interval_records":0,"service_field_records":0}
    objs=[]
    try:
        if ext==".json":objs=[json.loads(b)]
        elif ext==".jsonl":objs=[json.loads(l) for l in b.splitlines() if l.strip()]
        elif ext==".csv":
            rows=csv.DictReader(io.StringIO(b.decode("utf-8-sig")));objs=list(rows)
        else:
            rec["text_field_names"]=sorted(set(m[1] for line in b.decode("utf-8",errors="replace").splitlines() if (m:=re.match(r"^\s*([A-Za-z_][A-Za-z0-9_ -]{0,60})\s*[:=]",line))))[:80]
            return rec,[]
    except (ValueError,UnicodeError) as exc:
        rec["parse_error"]=type(exc).__name__;return rec,[]
    fields=set();intervals=[]
    for obj in objs:
        for d in dicts(obj):
            fields.update(safe_keys(d))
            service=d.get("service",d.get("target_service"))
            if isinstance(service,str) and service:rec["service_field_records"]+=1
            # Only explicit documented Unix field pairs, never filename-derived labels.
            a=d.get("fault_start_unix");e=d.get("fault_end_unix")
            if isinstance(service,str) and service and a is not None and e is not None:
                try:
                    a=float(a);e=float(e)
                    if 1e9<a<e<2e9:
                        rec["explicit_interval_records"]+=1
                        intervals.append((service,a,e))
                except (ValueError,TypeError):pass
    rec["keys"]=sorted(fields)[:120]
    return rec,intervals
def schema(b,name):
    if name.endswith(".csv"):
        r=csv.reader(io.StringIO(b.decode("utf-8-sig")));head=next(r,[])
        n=0;bad=0
        for row in r:n+=1;bad+=len(row)!=len(head)
        return {"columns":[k for k in head if FIELD.fullmatch(k)],"rows":n,"ragged_rows":bad}
    d=json.loads(b)
    # Only shape and structural keys; never metric values or raw records.
    if isinstance(d,dict):
        return {"type":"dict","top_level_count":len(d),"keys":safe_keys(d),"value_types":dict(Counter(type(v).__name__ for v in d.values()))}
    return {"type":type(d).__name__,"length":len(d) if isinstance(d,list) else None,"first_keys":safe_keys(d[0]) if isinstance(d,list) and d and isinstance(d[0],dict) else []}
def main(out):
    out.mkdir(parents=True,exist_ok=True);r={"scope":"campaign-specific metadata and 3 fixed snapshot schema probes; no evaluation","status":"HOLD"}
    reader=None
    try:
        m=metadata(22942816);assert m["id"]==22942816 and m["access"]=="open" and m["license"]=="cc-by-4.0"
        f={v["name"]:v for v in m["files"]}
        assert all(f[n]["bytes"]==s and f[n]["checksum"]=="md5:"+h for n,(s,h) in {NAME:prev.ARCHIVES[NAME],**FILES}.items())
        b={n:acquire(n,*FILES[n]) for n in FILES}
        assert all(hashlib.sha256(v).hexdigest()==EXPECTED[n] for n,v in b.items())
        assert audit(b[ZIP])["label_structure_pass"]
        # Reuse verified original README for exact source context in retained artifact.
        (out/"publisher_README.md").write_bytes(b["README.md"])
        with zipfile.ZipFile(io.BytesIO(b[ZIP])) as z:
            a4=[json.loads(z.read(i)) for i in z.infolist() if not i.is_dir() and PurePosixPath(i.filename).name.startswith("injection_")]
        assert len(a4)==180
        anomaly=[(float(x["fault_start_unix"]),float(x["fault_end_unix"])) for x in a4]
        r["anomaly_interval_bounds"]=[min(a for a,e in anomaly),max(e for a,e in anomaly)]
        size=prev.ARCHIVES[NAME][0];reader=Reader("https://zenodo.org/records/22942816/files/"+NAME+"?download=1",size)
        with zipfile.ZipFile(reader) as z:
            d=prev.inventory(z)
            assert d["directory_safety_pass"] and d["entries"]==12216
            groups=defaultdict(dict);other=[]
            for i in z.infolist():
                if i.is_dir():continue
                match=SNAP.fullmatch(i.filename)
                if match:groups[int(match[1])][match[2]]=i
                else:other.append(i)
            complete=sorted(t for t,x in groups.items() if set(x)==REQUIRED)
            r["snapshot_inventory"]={"timestamp_folders":len(groups),"complete":len(complete),"incomplete":len(groups)-len(complete),"other_files":len(other),"bounds":[min(complete),max(complete)] if complete else None,"anomaly_interval_timestamp_overlap":sum(any(a<=t<e for a,e in anomaly) for t in complete)}
            candidates=[i for i in other if META.search(i.filename) and PurePosixPath(i.filename).suffix.lower() in (".json",".jsonl",".txt",".csv")]
            r["metadata_inventory"]={"candidate_count":len(candidates),"other_paths":[i.filename for i in sorted(other,key=lambda v:v.filename)[:150]],"candidate_declared_bytes":sum(i.file_size for i in candidates)}
            r["metadata_members"]=[];r["read_errors"]=[];intervals=[]
            selected=[i for i in sorted(candidates,key=lambda v:v.filename) if i.file_size<=256_000]
            if len(selected)>120 or sum(i.file_size for i in selected)>4_000_000:raise ValueError("Metadata aggregate cap")
            for i in selected:
                try:
                    raw,v=read(z,i,256_000);info,it=inspect_meta(raw,i.filename);intervals.extend(it);r["metadata_members"].append({**v,**info})
                except Exception as exc:r["read_errors"].append({"path":i.filename,"type":type(exc).__name__})
                save(out/"linkage.json",r)
            unique=set(intervals)
            r["explicit_failure_metadata"]={"candidate_intervals":len(unique),"service_count":len({v[0] for v in unique}),"snapshots_within_candidate_intervals":sum(any(a<=t<e for _,a,e in unique) for t in complete),"intervals_require_campaign_confirmation":True}
            r["samples"]=[]
            if len(complete)>=3:
                ts=[complete[0],complete[len(complete)//2],complete[-1]]
                items=[(t,k,groups[t][k]) for t in ts for k in sorted(REQUIRED)]
                if sum(i.file_size for _,_,i in items)>30_000_000 or any(i.file_size>5_000_000 for _,_,i in items):raise ValueError("Snapshot cap")
                for t,k,i in items:
                    try:
                        raw,v=read(z,i,5_000_000);r["samples"].append({"snapshot":t,**v,"schema":schema(raw,k)})
                    except Exception as exc:r["read_errors"].append({"path":i.filename,"type":type(exc).__name__})
                    save(out/"linkage.json",r)
            h=Counter(x["sha256"] for x in r["samples"]);r["identical_sample_payload_groups"]=sum(n>1 for n in h.values())
            r["status"]="SCHEMA_REVIEW"
    except Exception as exc:r["error"]=type(exc).__name__+" "+str(exc)[:180]
    if reader:r.update(range_bytes=reader.received,range_requests=reader.requests)
    r["benchmark_qualified"]=False;r["raw_telemetry_exported"]=False;r["model_fits"]=0
    save(out/"linkage.json",r);print(json.dumps({k:v for k,v in r.items() if k!="metadata_members"},indent=2,allow_nan=False))
    return 0 if "snapshot_inventory" in r else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);raise SystemExit(main(p.parse_args().out))
