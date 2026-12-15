"""MM-02A: fixed, no-fit baseline diagnostic on exact MM-01B training cases."""
import argparse, hashlib, json, math, zipfile
from pathlib import Path
from urllib.request import Request,urlopen
from collections import Counter
from huggingface_hub import hf_hub_download
import pandas as pd

REV="8b6c06a7a15bcecdbf70b611a13b789c5925dc17"
DIGESTS={"features":"214dff27dcb36da5a971c058fe5f9651e13726e6405d5e7b0c4dcbfd8775219d","manifest":"424bd9925b4c577e4b3cae7c535375cef03a4badf46b7bc96be4d55d68c1b3a0"}
FIELDS={"M":("metrics",("median_shift_max",)),"L":("logs",("count_shift",)),"T":("traces",("count_shift","duration_log_median_shift","incoming_edge_shift","outgoing_edge_shift"))}
METHODS=("M","L","T","ML_equal","MLT_equal","MLT_text_equal")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def member(p,key,name):
    if sha(p)!=DIGESTS[key]:raise ValueError("Archive digest mismatch "+key)
    with zipfile.ZipFile(p) as z:
        if z.testzip() is not None:raise ValueError("CRC failure")
        return json.loads(z.read(name))
def normalized(values):
    # A missing or zero signal has zero score. Positive ties receive average
    # rank percentile relative to all candidates. No service-name tie break.
    n=len(values);good=sorted(x for x in values if x is not None and x>0)
    from bisect import bisect_left,bisect_right
    return [0.0 if x is None or x<=0 else (bisect_left(good,x)+bisect_right(good,x)+1)/(2*n) for x in values]
def score(rows,mod,fields):
    parts=[]
    for f in fields:
        vals=[]
        for row in rows:
            x=row["modalities"][mod]
            v=x.get(f) if x["available"] else None
            if v is not None and (not isinstance(v,(int,float)) or not math.isfinite(v) or v<0):raise ValueError("Invalid feature")
            vals.append(v)
        if any(v is not None for v in vals):parts.append(normalized(vals))
    return None if not parts else [sum(a)/len(parts) for a in zip(*parts)]
def mean(scores):
    valid=[x for x in scores if x is not None]
    return None if not valid else [sum(x)/len(valid) for x in zip(*valid)]
def methods(rows):
    m,l,t=[score(rows,*FIELDS[x]) for x in ("M","L","T")]
    lt=score(rows,"logs",("count_shift","token_distribution_shift"))
    return dict(zip(METHODS,(m,l,t,mean([m,l]),mean([m,l,t]),mean([m,lt,t]))))
def rank(scores,root):
    if scores is None or not any(x>0 for x in scores):return None
    if scores[root]<=0:return None
    return sum(x>=scores[root] for x in scores)
def metrics(rows):
    n=len(rows)
    return {"n":n,"abstentions":sum(r is None for r in rows),"ac1":sum(r==1 for r in rows)/n,"ac3":sum(r is not None and r<=3 for r in rows)/n,"mrr":sum(1/r if r else 0 for r in rows)/n}
def main(a):
    manifest=member(a.manifest,"manifest","mm01/manifest.json")
    features=member(a.features,"features","mm01b/feature_rows.json")
    if manifest["revision"]!=REV:raise ValueError("Wrong revision")
    samples={x["case"]:x for x in manifest["sample"]}
    split={x["case"]:x["split"] for x in manifest["split_manifest"]}
    if len(features)!=6 or {x["case"] for x in features}!=set(samples) or any(split[x]!="train" for x in samples):raise ValueError("Sample boundary")
    # First compute all scores without accessing ground truth.
    predictions=[]
    for case in features:
        rows=case["features"];names=[r["service"] for r in rows]
        if len(names)!=len(set(names)):raise ValueError("Duplicate service")
        predictions.append({"case":case["case"],"dataset":case["dataset"],"services":names,"scores":methods(rows)})
    prov=manifest["index"]
    p=Path(hf_hub_download("phamquiluan/RCAEval","cases.parquet",repo_type="dataset",revision=REV))
    if p.stat().st_size!=prov["bytes"] or sha(p)!=prov["sha256"]:raise ValueError("Index mismatch")
    idx=pd.read_parquet(p).set_index("case",verify_integrity=True)
    ledger=[]
    for row in predictions:
        root=str(idx.loc[row["case"],"root_cause_service"])
        if root not in row["services"]:raise ValueError("Root absent")
        k=row["services"].index(root)
        ledger.append({"case":row["case"],"dataset":row["dataset"],"ranks":{m:rank(s,k) for m,s in row["scores"].items()}})
    result={"scope":"six already observed train cases; no fit, no SOTA claim; oracle aligned retrospective; text feature descriptive only pending leakage audit","methods":{m:metrics([r["ranks"][m] for r in ledger]) for m in METHODS},
            "three_source_cases":{m:metrics([r["ranks"][m] for r in ledger if r["dataset"]!="RE2-SS"]) for m in METHODS},
            "ledger":ledger,"heldout_telemetry_downloaded":0,"new_model_training":False,"scientific_gate":"HOLD"}
    # Metadata only: official TORAI processed archive, no heldout telemetry.
    try:
        with urlopen(Request("https://api.figshare.com/v2/articles/31925976",headers={"User-Agent":"MM02-metadata-audit"}),timeout=20) as f:
            raw=f.read(1_000_001)
        if len(raw)>1_000_000:raise ValueError("Metadata cap")
        meta=json.loads(raw)
        result["torai_metadata"]={"id":meta.get("id"),"version":meta.get("version"),"license":meta.get("license"),"files":[{k:x.get(k) for k in ("id","name","size","computed_md5","downloadUrl")} for x in meta.get("files",[])]}
    except Exception as e:result["torai_metadata"]={"status":"UNAVAILABLE","reason":str(e)[:160]}
    a.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result,indent=2,allow_nan=False))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--features",type=Path,required=True);p.add_argument("--manifest",type=Path,required=True);p.add_argument("--out",type=Path,required=True);main(p.parse_args())
