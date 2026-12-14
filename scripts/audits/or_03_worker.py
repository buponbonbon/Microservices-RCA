"""Worker executed only inside a disposable network-disabled container."""
import argparse
import hashlib
import json
import os
import platform
from pathlib import Path
import subprocess
import sys
import sysconfig

def run(args,timeout=35):
    try:
        p=subprocess.run(args,capture_output=True,timeout=timeout,check=False)
        data=p.stdout+b"\n"+p.stderr
        return {"exit_code":p.returncode,"timed_out":False,"log_sha256":hashlib.sha256(data).hexdigest(),
                "stdout":p.stdout.decode("utf-8","replace")}
    except subprocess.TimeoutExpired:
        return {"exit_code":None,"timed_out":True,"log_sha256":None,"stdout":""}

def identity():
    return {"python":platform.python_version(),"implementation":platform.python_implementation(),
        "machine":platform.machine(),"libc":list(platform.libc_ver()),"os_release":Path("/etc/os-release").read_text(),
        "dpkg_status_sha256":hashlib.sha256(Path("/var/lib/dpkg/status").read_bytes()).hexdigest(),
        "python_binary_sha256":hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest(),
        "build":list(platform.python_build()),"config_args":sysconfig.get_config_var("CONFIG_ARGS"),
        "pip":run([sys.executable,"-m","pip","--version"])["stdout"].strip()}

def clean(r):return {k:v for k,v in r.items() if k!="stdout"}

def read_probe(r):
    if r["timed_out"]:return None
    lines=[s.removeprefix("OR03_PROBE ") for s in r["stdout"].splitlines() if s.startswith("OR03_PROBE ")]
    if len(lines)!=1:return None
    try:obj=json.loads(lines[0])
    except ValueError:return None
    if not isinstance(obj,dict):return None
    if (obj.get("status"),r["exit_code"]) not in {("pass",0),("fail",1)}:return None
    return obj

def evaluate(family,expected):
    output={"identity":identity(),"status":"TECHNICAL_FAILURE"}
    steps=output["steps"]={}
    def step(name,args,timeout=35):
        r=run(args,timeout);steps[name]=clean(r);return r
    files=sorted(Path("/wheels").glob("*.whl"))
    if not files:return output
    r=step("venv",[sys.executable,"-m","venv","--without-pip","/tmp/venv"])
    if r["exit_code"]!=0:return output
    py="/tmp/venv/bin/python"
    pip=[sys.executable,"-m","pip","--python",py,"--disable-pip-version-check"]
    r=step("install",pip+["install","--no-index","--no-deps","--no-compile","--no-cache-dir",*map(str,files)],60)
    if r["exit_code"]!=0:output["status"]="INSTALL_FAILURE";return output
    script="import json,importlib.metadata as m;print(json.dumps(sorted((d.metadata['Name'],d.version) for d in m.distributions())))"
    r=step("environment",[py,"-I","-c",script])
    if r["exit_code"]!=0:return output
    import re
    norm=lambda s:re.sub(r"[-_.]+","-",s).lower()
    try:got=sorted((norm(n),v) for n,v in json.loads(r["stdout"]))
    except (TypeError,ValueError):return output
    output["installed"]=got
    if got!=sorted(tuple(x) for x in expected):
        output["status"]="METADATA_MISMATCH";return output
    r=step("pip_check",pip+["check"])
    if r["exit_code"]!=0:
        output["status"]="DEPENDENCY_METADATA_CONFLICT";return output
    for kind in ("import","api"):
        r=step(kind,[py,"-I","/code/or_03_probe.py",family,kind])
        obj=read_probe(r);output[kind+"_result"]=obj
        if obj is None:
            output["status"]="TECHNICAL_FAILURE";return output
        if obj["status"]=="fail":
            output["status"]="IMPORT_FAILURE" if kind=="import" else "API_FAILURE";return output
    output["status"]="PASS"
    return output

def main():
    p=argparse.ArgumentParser();p.add_argument("--identity",action="store_true");p.add_argument("--family");p.add_argument("--expected");a=p.parse_args()
    data=identity() if a.identity else evaluate(a.family,json.loads(a.expected))
    print("OR03_WORKER "+json.dumps(data,ensure_ascii=True,allow_nan=False))
if __name__=="__main__":main()
