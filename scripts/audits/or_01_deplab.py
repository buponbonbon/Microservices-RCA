"""OR-01: data-only audit of published development experiment outcomes.
No package imports, smoke commands, validation records or model training.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import itertools
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

REV="0d1a71367063eb73d7a25bbed01276e1b9185805"
SHA="5a8585f77aad1d645439c84b2a79b0244d9353a89fcac4c44eabdaddd3394f80"
URL=f"https://huggingface.co/datasets/Abhisek987/deplab-dependency-compatibility/resolve/{REV}/deplab-development-results-v1.0.0.jsonl"
EXPECTED={"pass":12031,"resolution_failure":6410,"import_failure":2448,"smoke_test_failure":601}
POST={"import_failure","smoke_test_failure"}
SEALED={"boto3","botocore","s3transfer","celery","kombu","billiard"}

def acquire(path):
    h=hashlib.sha256();n=0
    with urlopen(Request(URL,headers={"User-Agent":"OR01-scientific-audit"}),timeout=90) as r,path.open("xb") as f:
        while chunk:=r.read(1024*1024):
            n+=len(chunk)
            if n>400_000_000:raise ValueError("File limit")
            h.update(chunk);f.write(chunk)
    if h.hexdigest()!=SHA:raise ValueError("Publisher SHA256 mismatch")
    return {"url":URL,"revision":REV,"bytes":n,"sha256":h.hexdigest(),"license":"CC BY 4.0"}

def norm(name):
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*",name):raise ValueError("Invalid package name")
    return re.sub(r"[-_.]+","-",name).lower()

def minor(v):
    if not isinstance(v,str) or not re.fullmatch(r"3\.(8|9|10|11|12|13|14)(?:\.\d+)?",v):raise ValueError("Unsupported interpreter")
    return int(v.split(".")[1])

def parse_env(row,pins):
    raw=row.get("installed_environment")
    if not isinstance(raw,list) or not raw:return None
    m={}
    for item in raw:
        if not isinstance(item,str) or item.count("==")!=1:raise ValueError("Invalid installed pin")
        n,v=item.split("==");n=norm(n)
        if not v or n in m:raise ValueError("Duplicate or missing installed version")
        m[n]=v
    if any(m.get(n)!=v for n,v in pins):raise ValueError("Installed direct pin mismatch")
    return tuple(sorted(m.items()))

def wheels(row,env):
    raw=row.get("installed_wheel_artifacts")
    if not isinstance(raw,list) or not raw or env is None:return None
    m={}
    for item in raw:
        if not isinstance(item,dict):return None
        try:n,v,h=norm(item["package"]),item["version"],item["sha256"]
        except (KeyError,ValueError):return None
        if n in m or not isinstance(h,str) or not re.fullmatch(r"[0-9a-f]{64}",h):return None
        m[n]=(v,h)
    if {(n,v) for n,(v,h) in m.items()}!=set(env):return None
    return tuple(sorted((n,v,h) for n,(v,h) in m.items()))

def parse(row):
    if row.get("schema_version")!="1.3.0" or row.get("measured") is not True:raise ValueError("Not measured schema 1.3")
    s=row["spec"];a,b=s["package_a"],s["package_b"]
    pins=((norm(a["name"]),a["version"]),(norm(b["name"]),b["version"]))
    if pins[0][0]==pins[1][0] or any(not isinstance(v,str) or not v for n,v in pins):raise ValueError("Invalid pair")
    if any(n in SEALED for n,v in pins):raise RuntimeError("Sealed package encountered in requested development")
    p=minor(s["python_version"]);r=row["runtime"]
    if minor(r["python_version"])!=p or s["os"]!="linux" or s["architecture"]!="x86_64" or r["os"]!=s["os"] or r["architecture"]!=s["architecture"]:raise ValueError("Runtime/spec mismatch")
    outcome=row["outcome"]
    if outcome not in EXPECTED:raise ValueError("Unexpected outcome")
    stages=row.get("stages")
    if not isinstance(stages,list) or not stages or not all(isinstance(x,dict) for x in stages) or any(x.get("timed_out") is True for x in stages):raise ValueError("Missing/timeout stage")
    env=None if outcome=="resolution_failure" else parse_env(row,pins)
    if outcome!="resolution_failure" and env is None:raise ValueError("Missing resolved closure")
    if outcome=="resolution_failure" and row.get("installed_environment"):raise ValueError("Resolution failure with environment")
    w=wheels(row,env);lock=row.get("artifact_lock_sha256")
    lock_known=isinstance(lock,str) and bool(re.fullmatch(r"[0-9a-f]{64}",lock))
    return {"key":(*pins,s["os"],s["architecture"]),"python":p,"outcome":outcome,"env":env,"wheels":w,
            "lock_known":lock_known,"runtime_version":r["python_version"],"uv":r.get("uv_version"),
            "kernel":r.get("kernel"),"libc":r.get("libc"),"started_at":row.get("started_at"),"stage_names":[str(t.get("stage","unknown")) for t in stages]}

def relation(a,b):
    return "unknown" if a is None or b is None else "same" if a==b else "changed"

def counts(rows):
    n=len(rows);source=sum(x["source"]=="pass" for x in rows);target=sum(x["target"]=="pass" for x in rows)
    forward=sum(x["source"]=="pass" and x["target"] in POST for x in rows)
    reverse=sum(x["target"]=="pass" and x["source"] in POST for x in rows)
    return {"n":n,"older_pass":source,"newer_pass":target,"pass_to_post_failure":forward,"reverse_pass_to_post_failure":reverse,
        "forward_rate":forward/source if source else None,"reverse_rate":reverse/target if target else None,
        "transitions":dict(Counter(x["source"]+"->"+x["target"] for x in rows))}

def audit(records,require_publisher=True):
    outcomes=Counter();ids=set();invalid=Counter();stages=Counter();duplicates=0;groups=defaultdict(lambda:defaultdict(list));raw_n=0
    for row in records:
        raw_n+=1
        outcomes[str(row.get("outcome"))]+=1
        cid=row.get("experiment_id")
        if not isinstance(cid,str) or not cid:invalid["missing_id"]+=1;continue
        if cid in ids:duplicates+=1
        ids.add(cid)
        try:v=parse(row)
        except (KeyError,TypeError,ValueError) as e:invalid[str(e)[:100]]+=1;continue
        # Sealed-package errors propagate and stop.
        groups[v["key"]][v["python"]].append(v)
        stages.update(v["stage_names"])
    rows=[];adjacency=Counter();ambiguous=0;conflicting=0
    for key,contexts in sorted(groups.items()):
        family=key[0][0]+"/"+key[1][0]
        for p,obs in contexts.items():
            if len(obs)>1:
                ambiguous+=1
                conflicting+=int(len({x["outcome"] for x in obs})>1)
        for p in range(8,14):
            a,b=contexts.get(p,[]),contexts.get(p+1,[])
            if not a and not b:continue
            if not a or not b:adjacency["missing_side"]+=1;continue
            if len(a)!=1 or len(b)!=1:adjacency["ambiguous_context"]+=1;continue
            x,y=a[0],b[0]
            if "resolution_failure" in (x["outcome"],y["outcome"]):
                adjacency["one_or_both_resolution_failures"]+=1;continue
            adjacency["both_resolved"]+=1
            rows.append({"family":family,"pair_id":hashlib.sha256(json.dumps(key,separators=(",",":")).encode()).hexdigest(),
                "from_python":p,"to_python":p+1,"source":x["outcome"],"target":y["outcome"],
                "closure":relation(x["env"],y["env"]),"wheels":relation(x["wheels"],y["wheels"]),
                "lock_known_both":x["lock_known"] and y["lock_known"],
                "uv_same":relation(x["uv"],y["uv"]),"kernel_same":relation(x["kernel"],y["kernel"]),
                "libc_same":relation(x["libc"],y["libc"])})
    families={f:counts([r for r in rows if r["family"]==f]) for f in sorted({r["family"] for r in rows})}
    rates=[x["forward_rate"] for x in families.values() if x["forward_rate"] is not None]
    integrity=(raw_n==21490 and dict(outcomes)==EXPECTED and duplicates==0) if require_publisher else duplicates==0
    eligible=integrity and not invalid and len(families)>=20 and len(rows)>=1000
    result={"raw_records":raw_n,"outcomes":dict(outcomes),"unique_ids":len(ids),"duplicate_ids":duplicates,"invalid_records":dict(invalid),
        "stage_names":dict(stages),"requested_pair_contexts":len(groups),"ambiguous_contexts":ambiguous,"conflicting_contexts":conflicting,
        "adjacency":dict(adjacency),"families_matched":len(families),"overall":counts(rows),"families":families,
        "macro_forward_rate":sum(rates)/len(rates) if rates else None,"macro_families":len(rates),
        "by_closure":{c:counts([r for r in rows if r["closure"]==c]) for c in ("same","changed","unknown")},
        "by_wheels":{c:counts([r for r in rows if r["wheels"]==c]) for c in ("same","changed","unknown")},
        "by_interpreter":{f"3.{p}->3.{p+1}":counts([r for r in rows if r["from_python"]==p]) for p in range(8,14)},
        "integrity_pass":integrity,"technical_support_screen":eligible,"scientific_gate":"HOLD",
        "validation_records_evaluated":0,"new_package_executions":0,
        "scope":"observed smoke outcomes; no independent labels or causal attribution; adjacent observations correlated"}
    return result,rows

def main():
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);p.add_argument("--download",type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True);prov=acquire(a.download)
    (a.output/"source.json").write_text(json.dumps(prov,indent=2))
    with a.download.open("rb") as f:
        result,rows=audit(json.loads(line) for line in f if line.strip())
    (a.output/"OR-01_evidence.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    (a.output/"OR-01_matched_transitions.json").write_text(json.dumps(rows,indent=2,allow_nan=False))
    print(json.dumps({k:v for k,v in result.items() if k!="families"},indent=2))
    return 0 if result["integrity_pass"] else 1
if __name__=="__main__":raise SystemExit(main())
