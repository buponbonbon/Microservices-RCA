"""Single pinned AnoMod ZIP feasibility audit; no telemetry/model export."""
import argparse,csv,hashlib,json,re,zipfile
from collections import Counter
from pathlib import Path,PurePosixPath
from urllib.request import Request,urlopen
from scripts.audits.mm_08_benchmark import metadata,save

SIZE=201917396
MD5="30c5835190c3550c5efc34d6be4f9238"
RECORD=18342898
URL="https://zenodo.org/records/18342898/files/AnoMod.zip?download=1"
MODS={"metrics":{"metric","metrics","metric_data"},"logs":{"log","logs","log_data"},"traces":{"trace","traces","trace_data"},"api":{"api_responses","api_response"},"coverage":{"coverage","coverage_data","coverage_report"}}
def obtain(path):
    m=metadata(RECORD)
    assert m["id"]==RECORD and m["access"]=="open" and m["license"]=="cc-by-4.0"
    assert m["files"]==[{"name":"AnoMod.zip","bytes":SIZE,"checksum":"md5:"+MD5}]
    n=0;h=hashlib.sha256();md=hashlib.md5()
    with urlopen(Request(URL,headers={"User-Agent":"MM08-A2-feasibility","Accept-Encoding":"identity"}),timeout=60) as r,path.open("xb") as f:
        while True:
            b=r.read(1024*1024)
            if not b:break
            n+=len(b)
            if n>SIZE:raise ValueError("Size cap")
            md.update(b);h.update(b);f.write(b)
    if n!=SIZE or md.hexdigest()!=MD5:raise ValueError("Archive integrity")
    return dict(bytes=n,md5=md.hexdigest(),sha256=h.hexdigest(),metadata=m)
def suite(parts):
    for x in parts:
        l=x.lower()
        if l in {"sn","sn_data","socialnetwork","social_network"}:return "SN"
        if l in {"tt","tt_data","trainticket","train-ticket","train_ticket"}:return "TT"
    return "UNRESOLVED"
def audit(path):
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        assert 0<len(infos)<=100000 and len(set(i.filename for i in infos))==len(infos)
        assert sum(i.file_size for i in infos)<=3_000_000_000
        if any(i.flag_bits&1 or PurePosixPath(i.filename).is_absolute() or ".." in PurePosixPath(i.filename).parts for i in infos):raise ValueError("Unsafe member")
        if z.testzip() is not None:raise ValueError("CRC failure")
        counts=Counter();ext=Counter();dirs=Counter();nested=Counter();meta=[];samples={}
        for i in infos:
            if i.is_dir():continue
            p=PurePosixPath(i.filename);parts=p.parts;s=suite(parts);low={x.lower() for x in parts}
            dirs["/".join(parts[:2])]+=1
            ext[s+":"+p.suffix.lower()]+=1
            if p.suffix.lower() in (".zip",".gz",".rar",".7z",".tar"):nested[s+":"+p.suffix.lower()]+=1
            for name,keys in MODS.items():
                if low&keys:
                    counts[s+":"+name]+=1
                    key=s+":"+name
                    if key not in samples and p.suffix.lower()==".csv" and i.file_size:
                        with z.open(i) as f: b=f.readline(16384)
                        # Header only; if not a conventional alphabetic column header, suppress.
                        row=next(csv.reader([b.decode("utf-8",errors="replace").strip()]),[])
                        if row and all(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:() /%-]{0,100}",x.strip()) for x in row[:40]):
                            samples[key]={"path":i.filename,"header":row[:40]}
                        else:samples[key]={"path":i.filename,"header":"unverified"}
            if len(meta)<100 and i.file_size<=1_000_000 and re.search(r"manifest|inject|fault|chaos|summary|metadata|readme|experiment",p.name,re.I) and p.suffix.lower() in (".json",".csv",".txt",".md",".yaml",".yml"):
                rec=dict(path=i.filename,bytes=i.file_size,kind=p.suffix.lower())
                if p.suffix.lower()==".json":
                    try:
                        d=json.loads(z.read(i))
                        if isinstance(d,dict):rec.update(keys=sorted(str(k)[:100] for k in d)[:80],list_counts={str(k)[:100]:len(v) for k,v in d.items() if isinstance(v,list)})
                        elif isinstance(d,list):rec.update(entries=len(d),first_keys=sorted(d[0])[:80] if d and isinstance(d[0],dict) else [])
                    except Exception:rec["json_parse"]="failed"
                meta.append(rec)
        return dict(zip_members=len(infos),uncompressed_bytes=sum(i.file_size for i in infos),crc_ok=True,top_level_inventory=dict(dirs.most_common(30)),modality_files=dict(counts),extensions=dict(ext),nested_archive_counts=dict(nested),header_samples=samples,manifest_candidates=meta,eligibility="REVIEW: require explicit root oracle, matching run IDs and usable normal/fault clock windows; no outcomes scored")
def main(out,cache):
    out.mkdir(parents=True,exist_ok=True);cache.mkdir(parents=True,exist_ok=True)
    result={"scope":"inventory and schema only","model_evaluation":False,"raw_exported":False}
    try:
        path=cache/"AnoMod.zip";result["archive"]=obtain(path);save(out/"anomod.json",result);result["inventory"]=audit(path)
    except Exception as e:
        result["status"]="HOLD";result["error"]=type(e).__name__+" "+str(e)[:200]
    save(out/"anomod.json",result);print(json.dumps(result,indent=2,allow_nan=False))
    return 0 if result.get("inventory",{}).get("crc_ok") else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);p.add_argument("cache",type=Path);a=p.parse_args();raise SystemExit(main(a.out,a.cache))
