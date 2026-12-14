"""OR-03 orchestrator: verify frozen sample/wheels and execute only isolated containers."""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urlsplit
from urllib.request import Request,urlopen
import zipfile

ZIP_SHA="9ac5c5fdc49c774cc759673b643478169f95c0e969acb49770b2fbe1af2b05da"
SAMPLE_SHA="7992319b6b4dd967185df837d7754b014e0153905f0f2bea2f8c5f95a4ac4bf1"
VERSIONS=("3.13.14","3.14.6")
FAMILIES={"httpx/anyio","httpx/httpcore","httpx/sniffio","typer/click"}
RUNTIME_FAIL={"IMPORT_FAILURE","API_FAILURE"}
VALID={"PASS",*RUNTIME_FAIL}
REPS=(1,2)

def digest(data):return hashlib.sha256(data).hexdigest()

def check_wheel(w):
    fn=w["filename"];url=w["url"];p=urlsplit(url)
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+\.whl",fn) or not re.fullmatch(r"[0-9a-f]{64}",w["sha256"]):raise ValueError("Invalid wheel identity")
    if p.scheme!="https" or p.netloc!="files.pythonhosted.org" or p.query or p.fragment or p.path.rsplit("/",1)[-1]!=fn:raise ValueError("Unapproved wheel URL")
    if type(w["size"]) is not int or not 0<w["size"]<=5_000_000:raise ValueError("Wheel exceeds bound")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*",w["package"]) or not isinstance(w["version"],str) or not w["version"]:raise ValueError("Invalid package metadata")

def load_sample(path):
    data=path.read_bytes()
    if digest(data)!=ZIP_SHA:raise ValueError("Frozen archive digest mismatch")
    with zipfile.ZipFile(path) as z:
        data=z.read("or02/OR-02_frozen_sample.json")
    if digest(data)!=SAMPLE_SHA:raise ValueError("Frozen sample digest mismatch")
    sample=json.loads(data);wheels={};ids=set();closures=set()
    if len(sample)!=16:raise ValueError("Sample size mismatch")
    for pair in sample:
        cid=pair["pair_id"];family=pair["family"];role=pair["role"]
        if not re.fullmatch(r"[0-9a-f]{64}",cid) or cid in ids or family not in FAMILIES or role not in {"failure","control"}:raise ValueError("Invalid pair identity")
        ids.add(cid)
        a,b=pair["source"],pair["target"]
        if (a["audit"]["python"],b["audit"]["python"])!=VERSIONS or a["outcome"]!="pass" or (b["outcome"] in {"import_failure","smoke_test_failure"})!=(role=="failure"):raise ValueError("Frozen labels mismatch")
        if b["outcome"] not in {"pass","import_failure","smoke_test_failure"}:raise ValueError("Unexpected historical outcome")
        source,target=a["artifacts"],b["artifacts"]
        canonical=lambda x:sorted(x,key=lambda w:w["package"])
        if canonical(source)!=canonical(target) or len({w["package"] for w in source})!=len(source):raise ValueError("Paired closure mismatch")
        if not set(family.split("/"))<=set(w["package"] for w in source):raise ValueError("Missing direct package")
        closure=tuple(sorted(w["sha256"] for w in source))
        if closure in closures:raise ValueError("Duplicate closure")
        closures.add(closure)
        for w in source:
            check_wheel(w)
            if w["sha256"] in wheels and wheels[w["sha256"]]!=w:raise ValueError("Inconsistent artifact identity")
            wheels[w["sha256"]]=w
    if Counter((x["family"],x["role"]) for x in sample)!=Counter({(f,r):2 for f in FAMILIES for r in ("failure","control")}):raise ValueError("Sample balance mismatch")
    if len(wheels)!=35 or sum(w["size"] for w in wheels.values())!=3682860:raise ValueError("Wheel inventory mismatch")
    return sample,wheels

def acquire(wheels,root):
    root.mkdir(parents=True,exist_ok=False);out=[]
    for sha,w in sorted(wheels.items()):
        target=root/sha;target.mkdir();path=target/w["filename"]
        h=hashlib.sha256();size=0
        with urlopen(Request(w["url"],headers={"User-Agent":"OR03-verified-wheel-acquisition"}),timeout=25) as r,path.open("xb") as f:
            if r.geturl()!=w["url"]:raise ValueError("Unexpected redirect")
            while chunk:=r.read(65536):
                size+=len(chunk)
                if size>w["size"]:raise ValueError("Artifact size exceeded")
                h.update(chunk);f.write(chunk)
        if size!=w["size"] or h.hexdigest()!=sha:raise ValueError("Artifact bytes mismatch")
        path.chmod(0o444)
        out.append({**w,"verified_bytes":size})
    return out

def docker_call(image,code,name,args,wheel_dir=None,timeout=160):
    cmd=["docker","run","--rm","--name",name,"--platform","linux/amd64","--network","none",
         "--read-only","--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","64",
         "--memory","512m","--cpus","1","--user","65534:65534","--tmpfs","/tmp:rw,nosuid,nodev,size=256m,mode=1777",
         "-e","HOME=/tmp","-e","PYTHONDONTWRITEBYTECODE=1","-e","PYTHONHASHSEED=0",
         "-v",str(code/"or_03_worker.py")+":/code/or_03_worker.py:ro",
         "-v",str(code/"or_03_probe.py")+":/code/or_03_probe.py:ro"]
    if wheel_dir is not None:cmd+=["-v",str(wheel_dir)+":/wheels:ro"]
    cmd+=[image,"python","-I","/code/or_03_worker.py",*args]
    try:
        p=subprocess.run(cmd,capture_output=True,timeout=timeout)
    except subprocess.TimeoutExpired:
        subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=15)
        return {"status":"TECHNICAL_TIMEOUT"}
    raw=p.stdout+b"\n"+p.stderr
    lines=[s.removeprefix("OR03_WORKER ") for s in p.stdout.decode("utf-8","replace").splitlines() if s.startswith("OR03_WORKER ")]
    if p.returncode or len(lines)!=1:return {"status":"TECHNICAL_FAILURE","container_exit":p.returncode,"log_sha256":digest(raw)}
    try:result=json.loads(lines[0])
    except ValueError:return {"status":"TECHNICAL_FAILURE","log_sha256":digest(raw)}
    if not isinstance(result,dict):return {"status":"TECHNICAL_FAILURE","log_sha256":digest(raw)}
    return result

def summarize(sample,rows):
    groups=defaultdict(dict)
    expected={(p["pair_id"],v,i) for p in sample for v in VERSIONS for i in REPS}
    observed={(r["pair_id"],r["version"],r["rep"]) for r in rows}
    if len(rows)!=len(expected) or observed!=expected:raise ValueError("Incomplete or duplicate run ledger")
    for r in rows:groups[r["pair_id"]][r["version"],r["rep"]]=r["status"]
    pairs=[]
    for p in sample:
        g=groups[p["pair_id"]];a=[g[VERSIONS[0],i] for i in REPS];b=[g[VERSIONS[1],i] for i in REPS]
        valid=all(s in VALID for s in a+b)
        repeatable=a[0]==a[1] and b[0]==b[1]
        match=valid and repeatable and a[0]=="PASS" and (b[0] in RUNTIME_FAIL if p["role"]=="failure" else b[0]=="PASS")
        pairs.append({"pair_id":p["pair_id"],"family":p["family"],"role":p["role"],"source_runs":a,"target_runs":b,
                      "valid":valid,"repeatable":repeatable,"matches_historical_direction":match})
    failures=[p for p in pairs if p["role"]=="failure" and p["matches_historical_direction"]]
    controls=[p for p in pairs if p["role"]=="control" and p["matches_historical_direction"]]
    families=sorted({p["family"] for p in failures})
    screen=len(failures)>=6 and len(controls)>=6 and len(families)>=3
    return {"attempted_runs":len(rows),"pairs":len(pairs),"statuses":dict(Counter(r["status"] for r in rows)),
            "valid_pairs":sum(p["valid"] for p in pairs),"repeatable_pairs":sum(p["repeatable"] for p in pairs),
            "matched_failure_pairs":len(failures),"matched_control_pairs":len(controls),"matched_failure_families":families,
            "readiness_screen":screen,"all_pairs_valid":all(p["valid"] for p in pairs),
            "pair_results":pairs,"scientific_gate":"HOLD","historical_reproduction":False,
            "validation_records_evaluated":0,"prior_rca_test_cases_evaluated":0,
            "decision":"DIAGNOSTIC_SIGNAL_REVIEW" if screen else "SCREEN_NOT_MET_REASSESS"}

def write(path,obj):path.write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")

def main():
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--work",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--image-313",required=True);p.add_argument("--image-314",required=True);a=p.parse_args()
    out=a.output;out.mkdir(parents=True,exist_ok=False)
    code=Path(__file__).resolve().parent;work=a.work.resolve();work.mkdir(parents=True,exist_ok=False);work.chmod(0o755)
    images=dict(zip(VERSIONS,(a.image_313,a.image_314)))
    if any(not re.fullmatch(r"sha256:[0-9a-f]{64}",i) for i in images.values()):raise ValueError("Require immutable Docker image IDs")
    sample,wheels=load_sample(a.archive)
    prov=acquire(wheels,work/"wheel-cache");write(out/"verified_wheels.json",prov)
    identities={}
    for v,image in images.items():
        info=docker_call(image,code,"or03-identity-"+v.replace(".",""),["--identity"])
        if info.get("python")!=v or info.get("machine")!="x86_64" or info.get("implementation")!="CPython" or 'VERSION_CODENAME=bookworm' not in info.get("os_release",""):raise ValueError("Exact runtime identity failed: "+v)
        identities[v]={"image_id":image,**info}
    write(out/"runtime_identities.json",identities)
    rows=[];pair_root=work/"pairs";pair_root.mkdir();pair_root.chmod(0o755)
    with (out/"partial_runs.jsonl").open("x") as ledger:
        for n,pair in enumerate(sample):
            cid=pair["pair_id"];folder=pair_root/cid;folder.mkdir();folder.chmod(0o755)
            expected=[]
            for w in pair["source"]["artifacts"]:
                dest=folder/w["filename"]
                if dest.exists():raise ValueError("Duplicate wheel filename")
                shutil.copyfile(work/"wheel-cache"/w["sha256"]/w["filename"],dest);dest.chmod(0o444)
                expected.append([w["package"],w["version"]])
            for v,image in images.items():
                for rep in REPS:
                    name=f"or03-{n}-{v.replace('.','')}-{rep}"
                    result=docker_call(image,code,name,["--family",pair["family"],"--expected",json.dumps(expected)],folder)
                    if "identity" in result:
                        identity=result["identity"]
                        if identity!= {k:x for k,x in identities[v].items() if k!="image_id"}:result={"status":"TECHNICAL_IDENTITY_MISMATCH"}
                    r={"pair_id":cid,"family":pair["family"],"role":pair["role"],"version":v,"rep":rep,**result}
                    rows.append(r);ledger.write(json.dumps(r,allow_nan=False)+"\n");ledger.flush()
            print(f"Pair {n+1}/16 {pair['family']} {pair['role']}:",[r["status"] for r in rows[-4:]],flush=True)
            shutil.rmtree(folder)
    write(out/"OR-03_runs.json",rows)
    e=summarize(sample,rows);e.update({"wheels_verified":len(prov),"wheel_bytes":sum(x["verified_bytes"] for x in prov),"source_archive_sha256":ZIP_SHA,"sample_sha256":SAMPLE_SHA,
       "same_os_package_fingerprint":identities[VERSIONS[0]]["dpkg_status_sha256"]==identities[VERSIONS[1]]["dpkg_status_sha256"],
       "same_libc":identities[VERSIONS[0]]["libc"]==identities[VERSIONS[1]]["libc"],
       "scope":"new exact-wheel diagnostic, not historical replay or pure interpreter causality; selected sample"})
    write(out/"OR-03_evidence.json",e)
    print(json.dumps(e,indent=2,allow_nan=False))
    return 0
if __name__=="__main__":raise SystemExit(main())
