"""Bounded independent dataset metadata, license and ZIP schema audit. No model evaluation."""
import argparse, hashlib, json, re, time, zipfile
from collections import Counter
from pathlib import Path, PurePosixPath
from urllib.request import Request,urlopen
from urllib.error import HTTPError

RECORDS={"AnoMod":18342898,"TaskProto":18859856,"Eadro":7615394,"Mendes":22942816}
EXPECTED={"SN_Dataset.zip":"a0fb50d1e55d8984e95ec4df3590729a","TT_Dataset.zip":"7cf5ed18879c80394f80cee7053fcbfa"}
OPEN={"cc-by-4.0","cc0-1.0","cc-by-3.0","mit"}
CAP=110_000_000
def get(url,cap):
    with urlopen(Request(url,headers={"User-Agent":"MM08-research-feasibility","Accept-Encoding":"identity"}),timeout=25) as r:
        data=r.read(cap+1)
        if len(data)>cap:raise ValueError("Metadata cap")
        return data
def metadata(rid):
    v=json.loads(get("https://zenodo.org/api/records/%d"%rid,1_000_000))
    m=v.get("metadata",{})
    lic=m.get("license") or {}
    if isinstance(lic,dict):lic=lic.get("id","")
    access=m.get("access_right") or v.get("access",{}).get("record")
    return dict(id=v.get("id"),title=m.get("title"),license=lic,access=access,doi=v.get("doi") or m.get("doi"),files=[dict(name=f.get("key"),bytes=f.get("size"),checksum=f.get("checksum")) for f in v.get("files",[])])
def save(path,v):path.write_text(json.dumps(v,indent=2,allow_nan=False)+"\n")
def acquire(rid,f,folder,limit):
    name=f["name"]
    assert name in EXPECTED and f["checksum"]=="md5:"+EXPECTED[name]
    n=int(f["bytes"])
    assert 0<n<=limit
    path=folder/name;md5=hashlib.md5();sha=hashlib.sha256();total=0
    with urlopen(Request("https://zenodo.org/records/%d/files/%s?download=1"%(rid,name),headers={"User-Agent":"MM08-research-feasibility","Accept-Encoding":"identity"}),timeout=60) as r, path.open("xb") as p:
        while True:
            b=r.read(1024*1024)
            if not b:break
            total+=len(b)
            if total>n or total>limit:raise ValueError("Archive transfer cap")
            md5.update(b);sha.update(b);p.write(b)
    if total!=n or md5.hexdigest()!=EXPECTED[name]:raise ValueError("Archive checksum mismatch")
    return path,{"bytes":total,"md5":md5.hexdigest(),"sha256":sha.hexdigest()}
def inspect(path,suite):
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if not 0<len(infos)<=50000 or len({i.filename for i in infos})!=len(infos) or sum(i.file_size for i in infos)>2_000_000_000:raise ValueError("ZIP inventory cap or duplicate")
        if any(i.flag_bits&1 or PurePosixPath(i.filename).is_absolute() or ".." in PurePosixPath(i.filename).parts for i in infos):raise ValueError("Unsafe archive member")
        if z.testzip() is not None:raise ValueError("CRC failure")
        names=[i.filename for i in infos if not i.is_dir()]
        categories=Counter(k for n in names for k in ("metrics","logs","traces") if k in PurePosixPath(n).parts)
        labels=[i for i in infos if re.fullmatch(suite+r"\.fault-.*\.json",PurePosixPath(i.filename).name)]
        if not labels:raise ValueError("No documented fault JSON")
        events=[]
        for i in labels:
            if i.file_size>2_000_000:raise ValueError("Label cap")
            d=json.loads(z.read(i))
            for f in d["faults"]:
                n=f["name"];typ=f["fault"];st=float(f["start"]);dur=float(f["duration"])
                if not isinstance(n,str) or not isinstance(typ,str) or not 1e9<st<2e9 or not 0<dur<86400:raise ValueError("Fault schema")
                events.append((n,typ,st,st+dur))
        if not events:raise ValueError("No fault events")
        unique=set(events);ordered=sorted(unique,key=lambda x:x[2]);overlap=sum(a[3]>b[2] for a,b in zip(ordered,ordered[1:]))
        heads={}
        for k in ("metrics","logs","traces"):
            cand=sorted(n for n in names if k in PurePosixPath(n).parts and n.lower().endswith(".csv"))
            if cand:
                with z.open(cand[0]) as f: line=f.readline(16384)
                heads[k]=dict(csv_files=len(cand),header_columns=line.decode("utf-8",errors="replace").strip().split(",")[:80])
        # Metric roster from observed file names, not label list. Match source-defined canonical labels only for audit.
        roster={PurePosixPath(n).stem for n in names if "metrics" in PurePosixPath(n).parts and n.endswith(".csv")}
        def canonical(n):
            if suite=="SN":
                n=n.replace("socialnetwork-","")
                if n.endswith("-1"):n=n[:-2]
                if n=="nginx-thrift":n="nginx-web-server"
            else:
                if n.startswith("dockercomposemanifests_"):n=n[len("dockercomposemanifests_"):]
                if n.endswith("_1"):n=n[:-2]
            return n
        return dict(suite=suite,zip_members=len(infos),uncompressed_bytes=sum(i.file_size for i in infos),crc_ok=True,modality_file_counts=dict(categories),label_files=len(labels),fault_records=len(events),unique_fault_records=len(unique),duplicate_fault_records=len(events)-len(unique),adjacent_overlapping_intervals=overlap,unique_scenario_groups=len({(canonical(n),t) for n,t,_,_ in unique}),fault_types=dict(Counter(t for _,t,_,_ in unique)),unique_target_services=len({canonical(n) for n,_,_,_ in unique}),observed_metric_service_names=len(roster),target_services_present_in_metric_roster=len({canonical(n) for n,_,_,_ in unique}&roster),headers=heads,earliest_injection=min(x[2] for x in unique),latest_injection=max(x[2] for x in unique),duration_min=min(x[3]-x[2] for x in unique),duration_max=max(x[3]-x[2] for x in unique),eligibility="REVIEW: inventory only; per-episode all-modal coverage/normal windows and independence not established")
def main(out,cache):
    out.mkdir(parents=True,exist_ok=True);cache.mkdir(parents=True,exist_ok=True)
    result={"metadata":{},"archives":{},"raw_exported":False,"model_evaluation":False}
    for name,rid in RECORDS.items():
        try:
            x=metadata(rid)
            if x["id"]!=rid:raise ValueError("Record identity")
            result["metadata"][name]=x
        except Exception as e:result["metadata"][name]={"status":"UNAVAILABLE","reason":type(e).__name__+" "+str(e)[:160]}
        save(out/"benchmark.json",result)
    try:
        data=get("https://anonymous.4open.science/r/microservo",256000)
        result["microservo"]={"status":"RESPONSE_ONLY","bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"license_verified":False}
    except Exception as e:result["microservo"]={"status":"UNAVAILABLE","reason":type(e).__name__+" "+str(e)[:160]}
    tp=result["metadata"].get("TaskProto",{});orig=result["metadata"].get("Eadro",{})
    if tp.get("access")!="open" or orig.get("access")!="open" or tp.get("license") not in OPEN or orig.get("license") not in OPEN:
        result["taskproto_decision"]="HOLD: both original and derivative open permissive terms not verified by runner"
    else:
        files={f["name"]:f for f in tp["files"]};used=0
        if set(files)!=set(EXPECTED) or any(files[n]["checksum"]!="md5:"+h for n,h in EXPECTED.items()) or sum(int(f["bytes"]) for f in files.values())>CAP:
            result["taskproto_decision"]="HOLD: published file metadata mismatch"
        else:
            for n in EXPECTED:
                try:
                    p,d=acquire(RECORDS["TaskProto"],files[n],cache,CAP-used);used+=d["bytes"]
                    result["archives"][n]={**d,**inspect(p,n[:2])}
                except Exception as e:
                    result["archives"][n]={"status":"FAILED","reason":type(e).__name__+" "+str(e)[:180]}
                    # Do not attempt another large transfer after a failed first transfer.
                    break
                finally:save(out/"benchmark.json",result)
            result["taskproto_decision"]="REVIEW: checked archives; no eligibility or model result yet" if len(result["archives"])==2 and all(v.get("crc_ok") for v in result["archives"].values()) else "HOLD: archive retrieval or schema failed"
    save(out/"benchmark.json",result);print(json.dumps(result,indent=2,allow_nan=False))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);p.add_argument("cache",type=Path);a=p.parse_args();main(a.out,a.cache)
