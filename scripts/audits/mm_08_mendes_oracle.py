"""MM08-A4: validate only three small published Mendes metadata/label files."""
import argparse,datetime,hashlib,io,json,math,re,zipfile
from collections import Counter
from pathlib import Path,PurePosixPath
from urllib.request import urlopen,Request
from scripts.audits.mm_08_benchmark import metadata,save
FILES={"README.md":(15064,"724ce93bc499b2bf5a53bf0ba7073f8b"),"SHA256SUMS.txt":(568,"c1648e8e966c0b64c7cbc981e4ab0f24"),"tt_train_ticket_anomaly_injection_logs.zip":(100491,"3ace9aababb5328429b9bfd50aa7c529")}
ZIP="tt_train_ticket_anomaly_injection_logs.zip"
def acquire(name,n,md5):
    with urlopen(Request("https://zenodo.org/records/22942816/files/"+name+"?download=1",headers={"User-Agent":"MM08-A4-oracle","Accept-Encoding":"identity"}),timeout=30) as f:b=f.read(n+1)
    if len(b)!=n or hashlib.md5(b).hexdigest()!=md5:raise ValueError("Published file mismatch")
    return b
def time_value(x):
    if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not 1e9<x<2e9:raise ValueError("Timestamp")
    return float(x)
def utc_value(x):
    d=datetime.datetime.fromisoformat(x.replace("Z","+00:00"))
    # UTC is explicit in the publisher's field names, but record whether timezone is present.
    naive=d.tzinfo is None
    if naive:d=d.replace(tzinfo=datetime.timezone.utc)
    return d.timestamp(),naive
def audit(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        inf=z.infolist()
        assert len(inf)<=200 and len(set(i.filename for i in inf))==len(inf) and sum(i.file_size for i in inf)<=1_000_000
        assert all(not i.flag_bits&1 and not PurePosixPath(i.filename).is_absolute() and ".." not in PurePosixPath(i.filename).parts for i in inf)
        assert z.testzip() is None
        rows=[];schedules=[];errors=[];naive=0;utc_disagreement=0;duration_disagreement=0;recovery_issue=0;identity_disagreement=0
        for i in inf:
            if i.is_dir():continue
            p=PurePosixPath(i.filename)
            if p.name=="schedule.json":schedules.append(json.loads(z.read(i)));continue
            ma=re.fullmatch(r"injection_(\d+)_(.+)_([a-z]+)_r(\d+)\.json",p.name)
            if not ma:errors.append("Unexpected member type");continue
            try:
                d=json.loads(z.read(i));idx=int(d["index"]);service=d["service"];fault=d["fault_type"];rep=int(d["rep"]);iid=d["injection_id"]
                if not isinstance(service,str) or not isinstance(fault,str) or not isinstance(iid,str) or not iid:raise ValueError("Invalid identity")
                if (idx,service,fault,rep)!=(int(ma[1]),ma[2],ma[3],int(ma[4])):identity_disagreement+=1
                a,b,rs,re_,es,ee=[time_value(d[k]) for k in ("fault_start_unix","fault_end_unix","recovery_start_unix","recovery_end_unix","exclude_start_unix","exclude_end_unix")]
                if b<=a:raise ValueError("Invalid fault interval")
                if not (rs>=b and re_>=rs and ee>=es):recovery_issue+=1
                for key,x in [("fault_start_utc",a),("fault_end_utc",b),("recovery_start_utc",rs),("recovery_end_utc",re_)]:
                    u,n=utc_value(d[key]);naive+=int(n);utc_disagreement+=int(abs(u-x)>1)
                duration_disagreement+=int(abs(float(d["fault_duration_seconds"])-(b-a))>1)
                rows.append(dict(index=idx,service=service,fault=fault,rep=rep,iid=iid,a=a,b=b,rs=rs,re=re_,es=es,ee=ee))
            except Exception as e:errors.append(type(e).__name__)
        groups=Counter((r["service"],r["fault"]) for r in rows);sc=Counter(r["service"] for r in rows);fc=Counter(r["fault"] for r in rows)
        ordered=sorted(rows,key=lambda r:r["a"])
        overlaps=sum(a["b"]>b["a"] for a,b in zip(ordered,ordered[1:]))
        schedule_rows=None
        if len(schedules)==1:
            v=schedules[0]
            if isinstance(v,dict):
                matches=[x for x in v.values() if isinstance(x,list) and x and isinstance(x[0],dict) and {"service","fault_type","rep"}<=x[0].keys()]
                v=matches[0] if len(matches)==1 else None
            if isinstance(v,list) and all(isinstance(x,dict) and {"service","fault_type","rep"}<=x.keys() for x in v):
                schedule_rows=[(x["service"],x["fault_type"],int(x["rep"])) for x in v]
        actual=[(r["service"],r["fault"],r["rep"]) for r in rows]
        result=dict(zip_members=len(inf),crc_ok=True,records=len(rows),parse_errors=errors,unique_indices=len({r["index"] for r in rows}),unique_injection_ids=len({r["iid"] for r in rows}),unique_group_repetitions=len(set(actual)),groups=len(groups),group_size_distribution=dict(Counter(groups.values())),service_counts=dict(sc),fault_counts=dict(fc),identity_disagreements=identity_disagreement,utc_disagreements=utc_disagreement,timezone_naive_fields=naive,duration_disagreements=duration_disagreement,recovery_order_issues=recovery_issue,adjacent_fault_overlaps=overlaps,schedule_records=None if schedule_rows is None else len(schedule_rows),schedule_multiset_matches=None if schedule_rows is None else Counter(schedule_rows)==Counter(actual),duration_min=min((r["b"]-r["a"] for r in rows),default=None),duration_max=max((r["b"]-r["a"] for r in rows),default=None))
        result["label_structure_pass"]=len(rows)==180 and not errors and len(groups)==30 and set(groups.values())=={6} and len(set(actual))==180 and result["unique_indices"]==result["unique_injection_ids"]==180 and not identity_disagreement and not utc_disagreement and not overlaps and result["schedule_multiset_matches"] is not False
        return result
def main(out):
    out.mkdir(parents=True,exist_ok=True);r=dict(scope="metadata and injection-log schema only; no telemetry or scores",status="HOLD")
    try:
        m=metadata(22942816);assert m["id"]==22942816 and m["access"]=="open" and m["license"]=="cc-by-4.0"
        f={x["name"]:x for x in m["files"]};assert all(f[n]["bytes"]==s and f[n]["checksum"]=="md5:"+h for n,(s,h) in FILES.items())
        b={n:acquire(n,s,h) for n,(s,h) in FILES.items()}
        r["files"]={n:dict(bytes=len(v),sha256=hashlib.sha256(v).hexdigest(),md5=hashlib.md5(v).hexdigest()) for n,v in b.items()}
        sums={}
        for line in b["SHA256SUMS.txt"].decode().splitlines():
            x=line.split(maxsplit=1)
            if len(x)==2:sums[PurePosixPath(x[1].strip().lstrip("*")).name]=x[0].lower()
        if sums.get(ZIP)!=r["files"][ZIP]["sha256"]:raise ValueError("Publisher SHA256 mismatch")
        r["labels"]=audit(b[ZIP]);r["status"]="LABEL_STRUCTURE_REVIEW" if r["labels"]["label_structure_pass"] else "HOLD"
    except Exception as e:r["error"]=type(e).__name__+" "+str(e)[:160]
    save(out/"oracle.json",r);print(json.dumps(r,indent=2,allow_nan=False))
    return 0 if "labels" in r else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);raise SystemExit(main(p.parse_args().out))
