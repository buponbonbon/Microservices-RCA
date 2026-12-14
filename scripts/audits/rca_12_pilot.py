"""Bounded development-only SBFL replay. Run pickle reader in isolated container."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile
import numpy as np
import pandas as pd

BUDGETS=(0,1,5,10,20,50)
SEEDS=tuple(range(20))
BUGS=tuple(i for i in range(1,27) if i not in (2,23))

def load_matrix(frame, failing, faulty):
    if not isinstance(frame,pd.DataFrame) or not frame.index.is_unique or not frame.columns.is_unique:
        raise ValueError("Matrix identity")
    if not isinstance(frame.index,pd.MultiIndex) and not all(isinstance(t,tuple) for t in frame.index):
        raise ValueError("Expected line/method tuple index")
    methods=[str(t[0]) for t in frame.index]
    tests=[str(t) for t in frame.columns]
    if len(set(tests))!=len(tests) or not failing or not set(failing)<=set(tests):
        raise ValueError("Missing/duplicate test identities")
    names,groups=np.unique(methods,return_inverse=True)
    if not faulty or not set(faulty)<=set(names): raise ValueError("Missing mapped fault")
    v=frame.to_numpy()
    if v.ndim!=2 or v.size>80_000_000 or not np.issubdtype(v.dtype,np.number) and v.dtype!=bool or not np.isfinite(v).all():
        raise ValueError("Invalid matrix")
    # Match upstream: negative coverage treated as covered, positive as covered.
    X=(v!=0).T.copy()
    y=np.isin(tests,failing)
    root=np.isin(names,faulty)
    return X,y,tests,names,groups,root,{"tests":len(tests),"statements":len(methods),"methods":len(names),"failing":int(y.sum()),"faulty_methods":int(root.sum()),"negative_cells":int((v<0).sum()),"nonbinary_cells":int((~np.isin(v,[0,1])).sum())}

def scores(ef,ep,nf,groups,n_methods):
    d=np.sqrt(nf*(ef+ep));line=np.divide(ef,d,out=np.zeros_like(d,dtype=float),where=d>0)
    s=np.zeros(n_methods);np.maximum.at(s,groups,line);return s

def assess(s,root):
    # Worst-case ties, no success for zero score.
    positive=s>0; ranks=[int(np.sum(s>=x)) for x in s[root] if x>0]
    r=min(ranks) if ranks else len(s)+1
    if len(s)>=10 and int(positive.sum())>=10:
        threshold=np.partition(s,-10)[-10];top=np.flatnonzero(s>=threshold)
        top=tuple(map(int,top)) if len(top)==10 else None
    else:top=None
    return {"rank":r,"top1":r<=1,"top10":r<=10,"mrr":1/r if ranks else 0.,"top10_set":top}

def replay(X,y,tests,groups,root,order):
    # Initial failing test known; all later observations acquired in predetermined order.
    ef=np.zeros(X.shape[1],dtype=np.int64);ep=ef.copy();nf=0
    out=[];last=None;stable_stop=None
    for i,j in enumerate(order[:51]):
        if y[j]:ef+=X[j];nf+=1
        else:ep+=X[j]
        if i not in BUDGETS and i!=min(50,len(order)-1):continue
        v=assess(scores(ef,ep,nf,groups,len(root)),root)
        top=v.pop("top10_set")
        eligible=last is not None and top is not None
        stable=eligible and len(set(last)&set(top))/len(set(last)|set(top))>=.9
        v.update(additional_tests=i,eligible_stability=eligible,stable=stable)
        if stable and stable_stop is None:stable_stop=i
        out.append(v);last=top
    return out,stable_stop

def evaluate(frame,failing,faulty):
    X,y,tests,names,groups,root,meta=load_matrix(frame,failing,faulty)
    seed=min(np.flatnonzero(y),key=lambda i:tests[i])
    candidates=sorted((i for i in range(len(tests)) if i!=seed),key=lambda i:tests[i])
    if len(candidates)<50:raise ValueError("Fewer than 50 candidate tests")
    full=assess(scores(X[y].sum(axis=0),X[~y].sum(axis=0),int(y.sum()),groups,len(root)),root)
    full.pop("top10_set")
    runs=[]
    for policy,k in [("fixed",None)]+[("random",k) for k in SEEDS]:
        order=candidates if k is None else np.random.default_rng(k).permutation(candidates).tolist()
        trace,stop=replay(X,y,tests,groups,root,[seed,*order])
        runs.append({"policy":policy,"seed":k,"trace":trace,"stop_at":stop})
    return {"schema":meta,"full":full,"runs":runs}

def summarize(cases):
    eligible=[c for c in cases if "runs" in c]
    result={"eligible_bugs":len(eligible),"attempted_bugs":len(cases)}
    if not eligible:return result
    result["full_top10"]=float(np.mean([c["full"]["top10"] for c in eligible]))
    result["full_top1"]=float(np.mean([c["full"]["top1"] for c in eligible]))
    result["policies"]={}
    for policy in ("fixed","random"):
        per_bug=[]
        for c in eligible:
            runs=[r for r in c["runs"] if r["policy"]==policy]
            stable=[];unstable=[];stop=[];top={}
            for r in runs:
                for v in r["trace"]:
                    top.setdefault(v["additional_tests"],[]).append(v["top10"])
                    if v["eligible_stability"]:
                        (stable if v["stable"] else unstable).append(not v["top10"])
                s=r["stop_at"] if r["stop_at"] is not None else 50
                hit=next(v["top10"] for v in r["trace"] if v["additional_tests"]==s)
                stop.append((s,hit,r["stop_at"] is not None))
            per_bug.append({"budget_top10":{str(k):float(np.mean(v)) for k,v in top.items()},
                "stable_n":len(stable),"stable_wrong":sum(stable),"unstable_n":len(unstable),"unstable_wrong":sum(unstable),
                "stop_mean_tests":float(np.mean([v[0] for v in stop])),"stop_top10":float(np.mean([v[1] for v in stop])),
                "stop_coverage":float(np.mean([v[2] for v in stop]))})
        result["policies"][policy]={"budget_top10_bug_weighted":{str(k):float(np.mean([b["budget_top10"][str(k)] for b in per_bug])) for k in BUDGETS},
            "stable_checkpoints":sum(b["stable_n"] for b in per_bug),"stable_wrong_checkpoints":sum(b["stable_wrong"] for b in per_bug),
            "unstable_checkpoints":sum(b["unstable_n"] for b in per_bug),"unstable_wrong_checkpoints":sum(b["unstable_wrong"] for b in per_bug),
            "bugs_with_stable_wrong":sum(b["stable_wrong"]>0 for b in per_bug),
            "mean_additional_tests_stopping":float(np.mean([b["stop_mean_tests"] for b in per_bug])),
            "stop_top10_bug_weighted":float(np.mean([b["stop_top10"] for b in per_bug])),
            "early_stop_coverage_bug_weighted":float(np.mean([b["stop_coverage"] for b in per_bug]))}
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    base=a.input/"Defects4J-human-written-tests/data";a.output.mkdir(parents=True,exist_ok=True)
    cases=[];selected={};total=0
    with tarfile.open(base/"coverage_matrix/Lang.tar.bz2aa","r:bz2") as z:
        for m in z:
            path=PurePosixPath(m.name);total+=m.size
            if path.is_absolute() or ".." in path.parts or m.size>200_000_000 or total>2_000_000_000:raise ValueError("Archive limit")
            if m.isfile() and path.name in {f"Lang-{i}.pkl" for i in BUGS}:
                if path.name in selected:raise ValueError("Duplicate matrix member")
                selected[path.name]=m
        for i in BUGS:
            key=f"Lang-{i}"
            try:
                member=selected[key+".pkl"];data=z.extractfile(member).read()
                # Author-supplied pickle: intentionally restricted to offline no-network container.
                frame=pd.read_pickle(io.BytesIO(data))
                failing=(base/"failing_tests/Lang"/str(i)).read_text().splitlines()
                faulty=(base/"buggy_methods"/key).read_text().splitlines()
                r=evaluate(frame,[x.strip() for x in failing if x.strip()],[x.strip() for x in faulty if x.strip()])
                cases.append({"bug":key,"pickle_sha256":hashlib.sha256(data).hexdigest(),**r})
            except Exception as e:cases.append({"bug":key,"error_type":type(e).__name__,"error":str(e)[:180]})
            print(key,"PASS" if "runs" in cases[-1] else "HOLD",flush=True)
            (a.output/"RCA-12_cases.json").write_text(json.dumps(cases,indent=2,allow_nan=False))
    e=summarize(cases);e.update(scientific_gate="HOLD",scope="one project retrospective developer-written-test pool, not pre-fix availability or independent replication",original_rca_test_cases_evaluated=0)
    e["pilot_status"]="REVIEW" if e["eligible_bugs"]>=20 else "DATA_HOLD"
    (a.output/"RCA-12_evidence.json").write_text(json.dumps(e,indent=2,allow_nan=False))
    print(json.dumps(e,indent=2,allow_nan=False))
    return int(e["eligible_bugs"]<20)
if __name__=="__main__":raise SystemExit(main())
