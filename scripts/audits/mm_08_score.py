"""MM08 fixed disjoint-group clean-fit scoring, no tuning or held-out reader."""
import argparse,json,time,hashlib,zipfile
from collections import Counter
from pathlib import Path
import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier
from scripts.audits.mm_03c import cohort, source
from scripts.audits.mm_03d_revision import make
from scripts.audits.mm_03d import rank

REGIMES=("clean","service25","burst30","cadence5")
ARMS=("B_M","B_CHECK","REV")
METHODS=("TORAI","MS_BARO")+ARMS

def stats(r):
    return {"n":len(r),"hits1":sum(x==1 for x in r),"hits3":sum(0<x<=3 for x in r),"ac1":sum(x==1 for x in r)/len(r),"mrr":float(np.mean([1/x if x else 0 for x in r]))} if r else {"n":0}

def run(folder,out):
    start=time.monotonic()
    cs={r["case"]:r for r in cohort(folder/"manifest.zip")}
    test={k for k,v in cs.items() if v["shard"]==0}
    train=set(cs)-test
    assert len(test)==21 and len(train)==126
    assert not {cs[k]["group_hash"] for k in test}&{cs[k]["group_hash"] for k in train}
    receipts=json.loads(Path("docs/research/MM_03C_RECEIPTS.json").read_text())
    data={}
    for i in range(1,7):
        name="proc%d.zip"%i
        ref=receipts[name]
        with source.verified(folder/name,ref["sha256"]) as z:
            assert z.read("commit.txt").decode().strip()==ref["commit"]
            for r in map(json.loads,z.read("mm03c/rows.jsonl").splitlines()):
                assert r["case"] in train and r["case"] not in data and cs[r["case"]]["shard"]==i
                data[r["case"]]=r["runs"].get("clean",{}).get("features")
    assert set(data)==train
    used=sorted(c for c,f in data.items() if f)
    models={}
    for mode in ARMS:
        xs=[];ys=[];ws=[]
        for c in used:
            f=data[c];x,mask=make(f,mode);y=np.arange(len(f))==list(f).index(c.split("_")[1])
            assert mask[y].all() and np.isfinite(x).all()
            xs.append(x);ys.append(y);ws.append(np.where(y,.5,.5/(len(x)-1)))
        model=HistGradientBoostingClassifier(max_iter=60,max_depth=3,learning_rate=.08,l2_regularization=1,min_samples_leaf=8,early_stopping=False,random_state=17)
        model.fit(np.vstack(xs),np.concatenate(ys),sample_weight=np.concatenate(ws))
        models[mode]=model
    inv=json.loads((out/"inventory.json").read_text())
    rows=json.loads((out/"rows.json").read_text())
    assert len(inv)==len(rows)==21 and {v["case"] for v in inv}=={r["case"] for r in rows}==test
    ledger=[]
    for r in rows:
        c=r["case"];root=c.split("_")[1]
        assert r["group_hash"]==cs[c]["group_hash"]
        for g in REGIMES:
            s=r["runs"].get(g,{});f=s.get("features")
            row=dict(case=c,group=cs[c]["group_hash"],system=cs[c]["dataset"][-2:],regime=g,root_metric_available=False,ranks={},official_status={},outside={},metric_loss=s.get("metric_loss"),input_error=r.get("input_error",s.get("error")))
            for m in METHODS:
                result=0
                if m in ("TORAI","MS_BARO"):
                    o=s.get("official",{}).get(m,{})
                    row["official_status"][m]=o.get("status","no_input")
                    rr=o.get("ranks",[])
                    row["outside"][m]=sum(x not in (f or {}) for x in rr)
                    rr=[x for x in rr if x in (f or {})]
                    if root in rr and o.get("status")=="OK":result=rr.index(root)+1
                elif f:
                    x,mask=make(f,m)
                    score=np.where(mask,models[m].decision_function(x),-np.inf)
                    y=list(f).index(root) if root in f else -1
                    result=rank(score,y) or 0
                row["ranks"][m]=int(result)
            if f and root in f:row["root_metric_available"]=bool(f[root][0][0])
            ledger.append(row)
    assert len(ledger)==84 and len({(r["case"],r["regime"]) for r in ledger})==84
    def summarize(rs):return {m:stats([r["ranks"][m] for r in rs]) for m in METHODS}
    regimes={g:summarize([r for r in ledger if r["regime"]==g]) for g in REGIMES}
    stress=[r for r in ledger if r["regime"]!="clean"]
    comparisons={}
    for name,rs in [("clean",[r for r in ledger if r["regime"]=="clean"]),("stress",stress),("stress_root_M_present",[r for r in stress if r["root_metric_available"]]),("stress_root_M_absent",[r for r in stress if not r["root_metric_available"]])]:
        pairs={}
        for a in ("B_CHECK","REV"):
            for b in ("B_M","TORAI","MS_BARO","B_CHECK"):
                if a==b:continue
                gains=sum(r["ranks"][a]==1 and r["ranks"][b]!=1 for r in rs)
                losses=sum(r["ranks"][a]!=1 and r["ranks"][b]==1 for r in rs)
                conservative=sum(r["ranks"][a]==1 for r in rs)-sum(r["ranks"][b]==1 or (b in ("TORAI","MS_BARO") and r["official_status"][b]=="FAILED") for r in rs)
                pairs[a+"_vs_"+b]={"gains":gains,"losses":losses,"delta_pp":100*(gains-losses)/len(rs) if rs else None,"failed_as_hits_delta_pp":100*conservative/len(rs) if rs else None}
        comparisons[name]={"scores":summarize(rs),"pairs":pairs}
    result=dict(scope="one fixed train shard; processed telemetry perturbations, not production or independent confirmation; no tuning; no test access",train_attempted=126,train_supported=len(used),train_groups=len({cs[k]["group_hash"] for k in used}),eval_cases=21,eval_groups=7,fits=3,seed=17,sklearn=sklearn.__version__,numpy=np.__version__,regimes=regimes,comparisons=comparisons,per_system={s:summarize([r for r in stress if r["system"]==s]) for s in ("OB","SS","TT")},official_status=dict(Counter(m+":"+v for r in ledger for m,v in r["official_status"].items())),outside_union=sum(sum(r["outside"].values()) for r in ledger),wall_seconds=time.monotonic()-start,ledger=ledger,scientific_gate="HOLD")
    source.save(out/"scoring.json",result);print(json.dumps({k:v for k,v in result.items() if k!="ledger"},indent=2,allow_nan=False))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);p.add_argument("out",type=Path);a=p.parse_args();run(a.folder,a.out)
