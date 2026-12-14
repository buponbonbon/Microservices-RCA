"""Acquire only the frozen FDG input blobs, never upstream precomputed outcomes."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen, Request

def main():
    p=argparse.ArgumentParser();p.add_argument("--manifest",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();m=json.loads(a.manifest.read_text());a.out.mkdir(parents=True,exist_ok=False)
    if m["repository"]!="agb94/FDG-artifact" or m["commit"]!="5142005e7d9958d6f5b3f70ae7e6f30c4a179b9c":raise ValueError("Source mismatch")
    ledger=[]
    for e in m["files"]:
        name=e["path"];rel=Path(name)
        if rel.is_absolute() or ".." in rel.parts or "output" in rel.parts or e["size"]>13_000_000:raise ValueError("Unsafe or unbounded source")
        url=f"https://raw.githubusercontent.com/{m['repository']}/{m['commit']}/{name}"
        target=a.out/rel;target.parent.mkdir(parents=True,exist_ok=True)
        sha=hashlib.sha256();git=hashlib.sha1(b"blob "+str(e["size"]).encode()+b"\0");n=0
        with urlopen(Request(url,headers={"User-Agent":"RCA12-research-replay"}),timeout=45) as r,target.open("xb") as f:
            while True:
                chunk=r.read(65536)
                if not chunk:break
                n+=len(chunk)
                if n>e["size"]:raise ValueError("Blob size mismatch")
                sha.update(chunk);git.update(chunk);f.write(chunk)
        if n!=e["size"] or git.hexdigest()!=e["sha"]:raise ValueError("Blob identity mismatch")
        ledger.append({**e,"sha256":sha.hexdigest()})
    (a.out/"verified_inputs.json").write_text(json.dumps(ledger,indent=2))
    print("Verified",len(ledger),"pinned input blobs")
if __name__=="__main__":main()
