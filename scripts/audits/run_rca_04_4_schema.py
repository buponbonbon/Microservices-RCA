"""Bounded archive schema audit only. Never run detector/localizer or external code."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile
import tempfile
import zipfile
import numpy as np
import pandas as pd
import requests
from src.data.rcaeval_adapter import (_case_names,_parse_oracle_labels,anonymize_case_id,extract_service_from_metric_col)

SOURCES={
 "tt":("https://zenodo.org/records/14590730/files/RE1-TT.zip?download=1","48a26925ce47fd4bcfbedbae4f31475b",350_000_000),
 "fse":("https://zenodo.org/records/19522409/files/FSE_26_RCA_dataset_study_reviewer.tar.gz?download=1","16f0743b6feb20838f856d6e441e0c7b",120_000_000)
}
MAX_MEMBER=256*1024*1024
MAX_TOTAL=5*1024**3
MAX_ENTRIES=30000

def acquire(key,dest):
    url,expected,limit=SOURCES[key]
    md5=hashlib.md5(); sha=hashlib.sha256(); n=0
    with requests.get(url,stream=True,timeout=(20,90)) as r:
        r.raise_for_status()
        with dest.open("xb") as f:
            for chunk in r.iter_content(1024*1024):
                n+=len(chunk)
                if n>limit: raise ValueError("download bound exceeded")
                md5.update(chunk); sha.update(chunk); f.write(chunk)
    if md5.hexdigest()!=expected: raise ValueError("MD5 mismatch")
    return {"source":url,"bytes":n,"md5":md5.hexdigest(),"sha256":sha.hexdigest()}

def safe_name(name):
    p=PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or "\\" in name:
        raise ValueError("Unsafe archive path")
    return p

def audit_tt(path):
    rows=[]; errors=[]; seen=set(); signatures=defaultdict(list)
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)>MAX_ENTRIES or sum(i.file_size for i in infos)>MAX_TOTAL:
            raise ValueError("ZIP inventory bound exceeded")
        cases=defaultdict(dict)
        for i in infos:
            p=safe_name(i.filename)
            if i.file_size>MAX_MEMBER: raise ValueError("Member bound exceeded")
            if not i.is_dir() and p.name in ("data.csv","simple_data.csv","inject_time.txt"):
                if p.name in cases[p.parent]: raise ValueError("Duplicate member")
                cases[p.parent][p.name]=i
        for folder,files in sorted(cases.items(),key=lambda x:str(x[0])):
            try:
                raw,scenario=_case_names(Path(str(folder)))
                service,family=_parse_oracle_labels(scenario)
                cid=anonymize_case_id(raw,"train_ticket","RE1-TT")
                if cid in seen: raise ValueError("Duplicate incident identity")
                seen.add(cid)
                inj=float(z.read(files["inject_time.txt"]).decode().splitlines()[0])
                if not np.isfinite(inj): raise ValueError("Invalid injection timestamp")
                entry={"case_id":cid,"family":family,"scenario":hashlib.sha256(scenario.encode()).hexdigest()[:20],"variants":{}}
                for variant in ("data.csv","simple_data.csv"):
                    if variant not in files: continue
                    info=files[variant]
                    with z.open(info) as f:
                        header=pd.read_csv(f,nrows=0).columns.tolist()
                    with z.open(info) as f:
                        t=pd.to_numeric(pd.read_csv(f,usecols=["time"])["time"],errors="coerce").to_numpy(dtype=float)
                    tf=t[np.isfinite(t)]
                    if not len(tf): raise ValueError("Empty finite clock")
                    services={s for c in header if (s:=extract_service_from_metric_col(c)) is not None}
                    entry["variants"][variant]={"rows":len(t),"finite":len(tf),"removed":int(len(t)-len(tf)),
                        "ordered":bool((np.diff(tf)>=0).all()),"duplicates":int(len(tf)-len(np.unique(tf))),
                        "pre_seconds":float(inj-tf.min()),"post_seconds":float(tf.max()-inj),
                        "pre_rows":int((tf<inj).sum()),"post120_rows":int(((tf>=inj)&(tf<=inj+120)).sum()),
                        "median_step_seconds":float(np.median(np.diff(np.unique(tf)))) if len(np.unique(tf))>1 else None,
                        "candidate_services":len(services),"root_in_candidates":service in services,
                        "header_sha256":hashlib.sha256(json.dumps(header).encode()).hexdigest(),
                        "crc32":f"{info.CRC:08x}","uncompressed_bytes":info.file_size,
                        "time_sha256":hashlib.sha256(tf.astype("<f8").tobytes()).hexdigest()}
                    signatures[(variant,info.CRC,info.file_size)].append(cid)
                if not entry["variants"]: raise ValueError("No supported metric variant")
                rows.append(entry)
            except (ValueError,KeyError,IndexError,OSError) as exc:
                errors.append({"case_key_sha256":hashlib.sha256(str(folder).encode()).hexdigest(),"error_type":type(exc).__name__})
    summary={}
    for variant in ("data.csv","simple_data.csv"):
        rr=[r["variants"][variant] for r in rows if variant in r["variants"]]
        summary[variant]={"cases":len(rr),"root_in_candidates":sum(x["root_in_candidates"] for x in rr),
            "pre120_and_post120":sum(x["pre_seconds"]>=120 and x["post_seconds"]>=120 for x in rr),
            "strict_order":sum(x["ordered"] and not x["duplicates"] for x in rr),
            "at_least_65_pre_rows":sum(x["pre_rows"]>=65 for x in rr),
            "removed_timestamp_rows":sum(x["removed"] for x in rr)}
    paired=[r for r in rows if len(r["variants"])==2]
    return {"inventory_cases":len(cases),"audited_cases":len(rows),"errors":errors,"scenarios":len({r["scenario"] for r in rows}),
            "family_counts":dict(Counter(r["family"] for r in rows)),"variants":summary,
            "both_variants":len(paired),"same_clock_hash":sum(r["variants"]["data.csv"]["time_sha256"]==r["variants"]["simple_data.csv"]["time_sha256"] for r in paired),
            "duplicate_crc_size_groups":[v for v in signatures.values() if len(v)>1],
            "rows":rows,"independence":"same benchmark lineage; cross-cohort exact-content comparison not performed"}

def audit_fse(path):
    files=0; total=0; suffixes=Counter(); groups=Counter(); examples=[]; docs=[]; nested=0; seen=set()
    # Never extract or execute archive members. Only schema/header for candidate telemetry tables.
    with tarfile.open(path,"r|gz") as t:
        for m in t:
            p=safe_name(m.name); files+=1
            if files>MAX_ENTRIES or m.size>MAX_MEMBER: raise ValueError("Tar member bound exceeded")
            if m.name in seen: raise ValueError("Duplicate archive name")
            seen.add(m.name)
            total+=m.size
            if total>MAX_TOTAL: raise ValueError("Tar expansion bound exceeded")
            if not m.isfile(): continue
            suffixes[p.suffix.lower()]+=1
            groups["/".join(p.parts[:2])]+=1
            name=p.name.lower()
            low=str(p).lower()
            if name.startswith(("readme","license","notice","citation")) and len(docs)<40:
                docs.append(str(p))
            if name.endswith((".zip",".tar.gz",".tgz",".tar",".7z")): nested+=1
            # Exclude output/results and prediction/score paths, do not inspect values.
            blocked=any(k in low for k in ("result","output","prediction","score","paper_assets","report"))
            candidate=any(k in low for k in ("metric","telemetry","timeseries","time_series","normal","anomaly","benchmark","dataset"))
            if not blocked and candidate and p.suffix.lower() in (".csv",".parquet") and len(examples)<40:
                entry={"path":str(p),"bytes":m.size,"format":p.suffix.lower()}
                f=t.extractfile(m)
                if f is not None:
                    try:
                        if p.suffix.lower()==".csv":
                            line=f.readline(128*1024).decode("utf-8-sig")
                            fields=next(csv.reader([line]))
                        elif m.size<=32*1024*1024:
                            import pyarrow.parquet as pq
                            fields=pq.ParquetFile(io.BytesIO(f.read())).schema_arrow.names
                        else: fields=[]
                        # Output only schema flags, not names/values or raw data.
                        entry["field_count"]=len(fields)
                        entry["time_field"]=any(c.lower() in ("time","timestamp","event_time","ts","start_time","end_time") for c in fields)
                        entry["service_field"]=any(c.lower() in ("service","service_name","service_id","pod","pod_name","root_cause_service") for c in fields)
                        entry["recognized_metric_columns"]=sum(extract_service_from_metric_col(c) is not None for c in fields)
                    except Exception as exc: entry["schema_error"]=type(exc).__name__
                examples.append(entry)
    return {"entries":files,"declared_expanded_bytes":total,"extensions":dict(suffixes),
            "top_groups":dict(groups.most_common(40)),"doc_license_paths":docs,"nested_archives":nested,
            "sampled_schema_headers":examples,"timed_prepost_and_oracle_verified":False,
            "decision":"HOLD pending provenance, embedded data rights and full incident/time/label mapping"}

def main(argv=None):
    p=argparse.ArgumentParser(); p.add_argument("--output",type=Path,required=True); a=p.parse_args(argv)
    a.output.mkdir(parents=True,exist_ok=False)
    result={"schema_version":1,"scientific_gate":"HOLD","ranking_outcomes_evaluated":0,"original_test_cases_evaluated":0}
    with tempfile.TemporaryDirectory() as tmp:
        for key,fn in (("tt",audit_tt),("fse",audit_fse)):
            try:
                path=Path(tmp)/key
                provenance=acquire(key,path)
                result[key]={"provenance":provenance,"audit":fn(path)}
            except Exception as exc:
                result[key]={"error":type(exc).__name__+": "+str(exc)[:160]}
            (a.output/"RCA-04.4_schema_evidence.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    compact={k:({**v,"audit":{x:y for x,y in v["audit"].items() if x!="rows"}} if "audit" in v else v) for k,v in result.items() if k in SOURCES}
    print(json.dumps(compact,indent=2,allow_nan=False))
    return int(any("error" in result[k] for k in SOURCES))

if __name__=="__main__": raise SystemExit(main())
