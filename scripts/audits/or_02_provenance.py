"""OR-02: audit historical outcomes and provenance without executing recorded commands."""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit,quote
from urllib.request import Request,urlopen
from scripts.audits.or_01_deplab import acquire,parse,EXPECTED,POST,norm

INITIAL=datetime.fromisoformat("2026-07-21T00:38:36+00:00")
V3=datetime.fromisoformat("2026-07-26T21:54:25+00:00")
RESOLVED=["create_environment","capture_runtime","capture_toolchain","resolve_artifacts","install_exact_artifacts","capture_environment","smoke_test","cleanup_environment"]
FAILED=RESOLVED[:4]+["cleanup_environment"]
PROBE_HASH_KEYS={"smoke_script_sha256","smoke_sha256","probe_sha256","test_script_sha256","smoke_test_sha256","script_sha256"}
PROBE_CONTENT_KEYS={"smoke_script","smoke_script_content","probe_source","test_script_content","smoke_test_source"}
REV_KEYS={"runner_commit","source_commit","git_commit","runner_revision","smoke_revision","code_revision"}

def provenance_fields(row):
    found=set()
    def walk(x):
        if isinstance(x,dict):
            for k,v in x.items():
                if k in PROBE_HASH_KEYS and isinstance(v,str) and re.fullmatch(r"[0-9a-fA-F]{64}",v):found.add("script_hash:"+k)
                if k in PROBE_CONTENT_KEYS and isinstance(v,str) and v.strip():found.add("script_content:"+k)
                if k in REV_KEYS and isinstance(v,str) and re.fullmatch(r"[0-9a-fA-F]{40}",v):found.add("source_revision:"+k)
                if k not in {"stdout","stderr","normalized_error","command"}:walk(v)
        elif isinstance(x,list):
            for v in x:walk(v)
    walk(row)
    return sorted(found)

def marker_objects(s):
    out=[]
    for line in s.splitlines():
        if len(line)>4096 or not line.strip().startswith("{"):continue
        try:x=json.loads(line)
        except (ValueError,TypeError):continue
        if isinstance(x,dict):out.append(x)
    return out

def audit_stages(row):
    outcome=row["outcome"]; stages=row["stages"]; names=[s["stage"] for s in stages]
    expected=FAILED if outcome=="resolution_failure" else RESOLVED
    problems=[]
    if names!=expected:problems.append("stage_order")
    by={s["stage"]:s for s in stages}
    if len(by)!=len(stages):problems.append("duplicate_stage")
    for n in expected:
        s=by.get(n,{})
        code=s.get("exit_code")
        if s.get("timed_out") is not False:problems.append("timeout_flag")
        should_fail=(n=="resolve_artifacts" and outcome=="resolution_failure") or (n=="smoke_test" and outcome in POST)
        if type(code) is not int or (code==0)==should_fail:problems.append("exit_status:"+n)
    smoke=by.get("smoke_test",{});stdout=smoke.get("stdout","")
    objects=marker_objects(stdout) if isinstance(stdout,str) else []
    imports=any(v.get("deplab_stage")=="imports_passed" for v in objects)
    passmark=any(v.get("deplab_smoke")=="pass" for v in objects)
    # Audit the exact substring used by historical/public runner as well.
    runner_marker=isinstance(stdout,str) and '"deplab_stage": "imports_passed"' in stdout
    strength=sorted({str(v.get("strength")) for v in objects if v.get("deplab_smoke")=="pass"})
    if outcome!="resolution_failure":
        if imports!=(outcome!="import_failure"):problems.append("import_marker")
        if runner_marker!=(outcome!="import_failure"):problems.append("runner_marker")
        if passmark!=(outcome=="pass"):problems.append("completion_marker")
    cmd=smoke.get("command")
    script_filename_only=isinstance(cmd,list) and len(cmd)==2 and isinstance(cmd[1],str) and cmd[1].replace("\\","/").endswith("/smoke.py")
    dt=datetime.fromisoformat(row["started_at"].replace("Z","+00:00"))
    epoch="before_initial_public_commit" if dt<INITIAL else "before_v3_public_commit" if dt<V3 else "after_v3_public_commit"
    return {"problems":sorted(set(problems)),"imports_marker":imports,"completion_marker":passmark,
            "strength":strength,"script_filename_only":script_filename_only,"provenance_fields":provenance_fields(row),
            "source_epoch":epoch,"python":row["runtime"]["python_version"],
            "exception_type":row.get("exception_type") if row.get("exception_type") in {"ImportError","ModuleNotFoundError","AttributeError","TypeError","ValueError","RuntimeError","AssertionError","SyntaxError","OSError","NameError","KeyError","IndexError"} else ("other" if row.get("exception_type") else None)}

def artifact_specs(row):
    result=[]
    for w in row.get("installed_wheel_artifacts",[]):
        url=w.get("url","");p=urlsplit(url);fn=w.get("filename","")
        if p.scheme!="https" or p.hostname!="files.pythonhosted.org" or p.username or p.password or p.port or p.query or p.fragment or not re.fullmatch(r"[A-Za-z0-9_.+-]+\.whl",fn) or p.path.rsplit("/",1)[-1]!=fn or type(w.get("size")) is not int or not 0<w["size"]<=250_000_000:
            raise ValueError("unverified wheel metadata")
        result.append({"package":norm(w["package"]),"version":w["version"],"filename":fn,"sha256":w["sha256"],"size":w["size"],"url":url})
    return result

def metadata_lookup(key):
    n,v=key
    if not re.fullmatch(r"[A-Za-z0-9_.!+-]+",v):return None
    url="https://pypi.org/pypi/"+quote(n,safe="")+"/"+quote(v,safe="")+"/json"
    try:
        with urlopen(Request(url,headers={"User-Agent":"OR02-evidence-audit"}),timeout=12) as r:
            data=r.read(8_000_001)
        if len(data)>8_000_000:return None
        result=json.loads(data)
        return {(x["filename"],x["digests"]["sha256"],x["size"],x["url"]) for x in result["urls"] if x.get("packagetype")=="bdist_wheel"}
    except Exception:return None

def summarize_endpoints(rows):
    unique={r["id"]:r for r in rows}
    return {"unique_records":len(unique),"stage_consistent":sum(not r["audit"]["problems"] for r in unique.values()),
      "stage_issues":dict(Counter(p for r in unique.values() for p in r["audit"]["problems"])),
      "script_filename_only":sum(r["audit"]["script_filename_only"] for r in unique.values()),
      "explicit_probe_identity_candidates":sum(bool(r["audit"]["provenance_fields"]) for r in unique.values()),
      "provenance_fields":dict(Counter(p for r in unique.values() for p in r["audit"]["provenance_fields"])),
      "epochs":dict(Counter(r["audit"]["source_epoch"] for r in unique.values())),
      "python_versions":dict(Counter(r["audit"]["python"] for r in unique.values())),
      "pass_strength":dict(Counter(s for r in unique.values() if r["outcome"]=="pass" for s in r["audit"]["strength"])),
      "failure_types":dict(Counter(r["audit"]["exception_type"] or "none" for r in unique.values() if r["outcome"] in POST))}

def collect(records):
    groups=defaultdict(dict);outcomes=Counter();ids=set();all_problems=Counter();all_fields=Counter()
    for row in records:
        p=parse(row);cid=row["experiment_id"]
        if cid in ids or p["python"] in groups[p["key"]]:raise ValueError("duplicate context")
        ids.add(cid);outcomes[p["outcome"]]+=1
        check=audit_stages(row)
        all_problems.update(check["problems"]);all_fields.update(check["provenance_fields"])
        # Keep only structural audit and wheel metadata, not raw logs or commands.
        a=None
        if p["env"] is not None:
            try:a=artifact_specs(row)
            except (ValueError,KeyError,TypeError):pass
        groups[p["key"]][p["python"]]={"id":cid,"outcome":p["outcome"],"wheels":p["wheels"],"artifacts":a,"audit":check}
    failures=[];controls=[]
    for k,ctx in sorted(groups.items()):
        family=k[0][0]+"/"+k[1][0]
        pid=hashlib.sha256(json.dumps(k,separators=(",",":")).encode()).hexdigest()
        for minor in range(8,14):
            a,b=ctx.get(minor),ctx.get(minor+1)
            if not a or not b or a["outcome"]!="pass" or a["wheels"] is None or a["wheels"]!=b["wheels"]:continue
            pair={"family":family,"pair_id":pid,"from_python":minor,"source":a,"target":b}
            if b["outcome"] in POST:failures.append(pair)
            elif b["outcome"]=="pass":controls.append(pair)
    return outcomes,ids,all_problems,all_fields,failures,controls

def select(failures,controls):
    result=[];used=set()
    key=lambda v:(v["pair_id"],v["from_python"])
    for f in sorted({v["family"] for v in failures}):
        for v in sorted((x for x in failures if x["family"]==f),key=key)[:2]:
            result.append({"role":"failure",**v})
            cs=sorted((x for x in controls if x["family"]==f and x["from_python"]==v["from_python"] and key(x) not in used),key=key)
            if cs:
                c=cs[0];used.add(key(c));result.append({"role":"control","matched_failure_pair_id":v["pair_id"],**c})
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument("--download",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False);source=acquire(a.download)
    with a.download.open("rb") as f:outcomes,ids,issues,fields,failures,controls=collect(json.loads(line) for line in f if line.strip())
    if len(ids)!=21490 or dict(outcomes)!=EXPECTED or len(failures)!=67:raise ValueError("OR-01 evidence mismatch")
    sample=select(failures,controls)
    artifacts={}
    missing=0
    for v in sample:
        for r in (v["source"],v["target"]):
            if not r["artifacts"]:missing+=1;continue
            for w in r["artifacts"]:artifacts[(w["package"],w["version"],w["filename"],w["sha256"])]=w
    keys=sorted({(w["package"],w["version"]) for w in artifacts.values()})
    limited=keys[:100]
    with ThreadPoolExecutor(max_workers=8) as pool:catalog=dict(zip(limited,pool.map(metadata_lookup,limited)))
    checks=[]
    for w in artifacts.values():
        data=catalog.get((w["package"],w["version"]))
        state="unknown" if data is None else "match" if (w["filename"],w["sha256"],w["size"],w["url"]) in data else "not_matched"
        checks.append({**w,"pypi_metadata":state})
    focus=summarize_endpoints([r for v in failures for r in (v["source"],v["target"])])
    # Exact identity requires authentication and matching historical source bytes; field presence alone is insufficient.
    e={"source":source,"development_records":len(ids),"outcomes":dict(outcomes),"all_stage_issue_counts":dict(issues),
       "all_explicit_provenance_fields":dict(fields),"same_wheel_forward_failures":len(failures),"same_wheel_pass_controls":len(controls),
       "focus":focus,"family_counts":dict(Counter(v["family"] for v in failures)),
       "selected_failures":sum(x["role"]=="failure" for x in sample),"selected_controls":sum(x["role"]=="control" for x in sample),
       "selected_endpoints":summarize_endpoints([r for v in sample for r in (v["source"],v["target"])]),
       "selected_endpoints_missing_artifact_metadata":missing,"pypi_release_queries":len(limited),"pypi_metadata_results":dict(Counter(x["pypi_metadata"] for x in checks)),
       "historical_probe_identity_verified":False,"interpreter_binary_identity_verified":False,"historical_replay_authorized":False,
       "new_package_executions":0,"validation_records_evaluated":0,"scientific_gate":"HOLD",
       "decision":"HISTORICAL_REPRODUCTION_HOLD: explicit authenticated matching probe bytes and interpreter identity not established; do not substitute current script"}
    def public_pair(v):
        return {**{k:x for k,x in v.items() if k not in ("source","target")},"source":{k:x for k,x in v["source"].items() if k!="wheels"},"target":{k:x for k,x in v["target"].items() if k!="wheels"}}
    for name,value in (("OR-02_evidence.json",e),("OR-02_focus_pairs.json",[public_pair(v) for v in failures]),("OR-02_frozen_sample.json",[public_pair(v) for v in sample]),("OR-02_wheel_metadata.json",checks)):
        (a.output/name).write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")
    print(json.dumps(e,indent=2))
if __name__=="__main__":main()
