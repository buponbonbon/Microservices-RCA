"""MM08: processed telemetry perturbations before feature extraction, train shard0 only."""
import argparse, json, signal, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from scripts.audits import mm_03c as base

REGIMES=("clean","service25","burst30","cadence5")
source=base.source
PRIOR_SHA="e53bbf296ed073310fd8c06347fe2506974099d55e652a26dc13d223fbd86b1b"

def perturb(data,reg,anchor,system):
    d={k:v.copy(deep=True) if isinstance(v,pd.DataFrame) else v for k,v in data.items()}
    m=d["metric"]
    cols=[c for c in m if c!="time"]
    names=sorted({base.pilot.identity(c,system,"metric") for c in cols})
    drop=set()
    if reg=="service25":
        drop=set(np.random.default_rng(17).permutation(names)[:len(names)//4])
        m=m[[c for c in m if c=="time" or base.pilot.identity(c,system,"metric") not in drop]]
    elif reg=="burst30":
        m=m[~((m.time>=anchor+30)&(m.time<anchor+60))]
    elif reg=="cadence5":
        t=m.time.to_numpy(float)-anchor
        if not np.equal(t,np.round(t)).all():raise ValueError("Noninteger metric grid")
        m=m[np.remainder(t,5)==0]
    elif reg!="clean":raise ValueError(reg)
    d["metric"]=m.reset_index(drop=True)
    if not (m.time<anchor).any() or not (m.time>=anchor).any():raise ValueError("Empty window side")
    for ch in base.CHANNELS[1:]:
        pd.testing.assert_frame_equal(data[ch],d[ch])
    if reg=="service25":
        assert len(drop)==len(names)//4
        assert set(names)-{base.pilot.identity(c,system,"metric") for c in m if c!="time"}==drop
    else:assert list(m.columns)==list(data["metric"].columns)
    return d,dict(rows_before=len(data["metric"]),rows_after=len(m),columns_before=len(cols),columns_after=len(m.columns)-1,services_before=len(names),services_dropped=len(drop))

def run(manifest,prior,out):
    from RCAEval.e2e.torai import torai
    from RCAEval.e2e.baro import mmbaro
    signal.signal(signal.SIGALRM,source.timeout_handler)
    out.mkdir(parents=True,exist_ok=True)
    with source.verified(prior,PRIOR_SHA) as z:
        assert z.read("commit.txt").decode().strip()=="a04d186bb11ebf23861cbe39c9399a3e58052c9c"
        old={r["case"]:r for r in map(json.loads,z.read("mm03c/rows.jsonl").splitlines())}
        prior_hash={r["name"]:r["sha256"] for r in json.loads(z.read("mm03c/members.json"))["hashes"]}
    cases=base.plan(manifest,0,base.pilot.index())
    assert len(cases)==21 and len({r["group_hash"] for r in cases})==7 and set(old)=={r["case"] for r in cases}
    source.save(out/"inventory.json",cases)
    reader=base.Reader();prov=[];rows=[]
    with zipfile.ZipFile(reader) as z:
        assert len(set(z.namelist()))==len(z.namelist())<=4000
        for c in cases:
            cid=c["case"];a=c["anchor"];sys=c["system"]
            rec={"case":cid,"dataset":c["dataset"],"group_hash":c["group_hash"],"runs":{}}
            try:
                p=len(prov);clean=source.load_case(z,c,prov)
                assert all(prior_hash.get(v["name"])==v["sha256"] for v in prov[p:]),"Source member mismatch"
                oldf=old[cid]["runs"]["clean"]["features"]
                check=base.features(clean,sys,a)
                assert list(check)==list(oldf) and np.allclose(list(check.values()),list(oldf.values()),rtol=1e-9,atol=1e-12),"Clean feature mismatch"
                rec["clean_feature_match"]=True
                for reg in REGIMES:
                    sub=rec["runs"][reg]={}
                    try:
                        d,loss=perturb(clean,reg,a,sys)
                        sub["metric_loss"]=loss
                        f=base.features(d,sys,a)
                        assert set(f)<=set(check)
                        sub["features"]=f
                        sub["official"]=base.official(d,sys,a,[("TORAI",torai),("MS_BARO",mmbaro)],f)
                    except Exception as e:sub["error"]=type(e).__name__+" "+str(e)[:160]
            except Exception as e:rec["input_error"]=type(e).__name__+" "+str(e)[:160]
            rows.append(rec);source.save(out/"rows.json",rows)
            source.save(out/"members.json",dict(hashes=prov,bytes=reader.received,requests=reader.requests))
            print("case",len(rows),"of",len(cases),"clean_match",rec.get("clean_feature_match",False),"regimes",len(rec["runs"]),rec.get("input_error",""),flush=True)
    source.save(out/"extraction.json",dict(attempted=len(cases),clean_feature_matches=sum(r.get("clean_feature_match",False) for r in rows),features=sum("features" in s for r in rows for s in r["runs"].values()),official_calls=sum(len(s.get("official",{})) for r in rows for s in r["runs"].values()),range_bytes=reader.received,range_requests=reader.requests,heldout_telemetry_downloaded=0))
    # Fail-closed on changed inputs, but permit scoring complete failure-inclusive ledger.
    assert len(rows)==21
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("manifest",type=Path);p.add_argument("prior",type=Path);p.add_argument("out",type=Path);a=p.parse_args();run(a.manifest,a.prior,a.out)
