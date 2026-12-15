"""MM-03B stress: same processed telemetry interventions for official baselines.
Reuses frozen training sample, verifies regenerated features against MM-03A/03B
feature-level interventions. No extra training, validation/test or tuning.
"""
import argparse, hashlib, json, re, signal, time, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from scripts.audits.mm_02b_official import RangeZip,verified,load_case,coarse,save,summarize,timeout_handler,MANIFEST_SHA
from scripts.audits.mm_02c_matched import select,index,summaries
from scripts.audits.mm_03a_ranker import load,perturb,SHA
REGIMES=("no_logs","no_traces","permuted_logs")
CH=("metric","logts","tracets_err","tracets_lat")
METHODS=("TORAI","MS_BARO")
EMPTY=dict(available=False,valid_fraction=0.,z_max=None,z_mean=None,shift_max=None)

def transform(data,c,reg):
    d={k:v.copy(deep=True) if isinstance(v,pd.DataFrame) else v for k,v in data.items()}
    if reg=="no_logs":
        d["logts"]=d["logts"][["time"]].copy()
    elif reg=="no_traces":
        # Preserve grid only; no trace evidence. SS already lacks traces.
        for k in CH[2:]:
            if not d[k].empty:d[k]=d[k][["time"]].copy()
    elif reg=="permuted_logs":
        names=[r["service"] for r in c["rows"] if r["modalities"]["logts"]["available"]]
        rng=np.random.default_rng(int.from_bytes(hashlib.sha256((c["case"]+"20261215").encode()).digest()[:8],"big"))
        permutation=rng.permutation(len(names))
        # Feature transform destination i receives source permutation[i].
        dest={names[j]:names[i] for i,j in enumerate(permutation)}
        rename={}
        for col in d["logts"]:
            if col=="time":continue
            s,suffix=col.split("_",1)
            rename[col]=dest.get(s,s)+"_"+suffix
        d["logts"]=d["logts"].rename(columns=rename)
        if not d["logts"].columns.is_unique:raise ValueError("Permutation created duplicate columns")
    else:raise ValueError(reg)
    return d

def check_features(data,c,reg,system,anchor):
    observed={r["service"]:r["modalities"] for r in summaries(data,system,anchor)}
    expected=perturb(c,reg);names={r["service"] for r in expected}
    if set(observed)-names:raise ValueError("Candidate set expanded")
    for r in expected:
        actual=observed.get(r["service"],{k:EMPTY for k in CH})
        for k in CH:
            a=actual[k];b=r["modalities"][k]
            if a["available"]!=b["available"]:raise ValueError("Availability mismatch")
            for f in ("valid_fraction","z_max","z_mean","shift_max"):
                x,y=a[f],b[f]
                if x is None or y is None:
                    if x is not y:raise ValueError("Null mismatch")
                elif not np.isclose(x,y,rtol=1e-9,atol=1e-12):raise ValueError("Numeric feature mismatch")
    return names

def main(a):
    a.out.mkdir(parents=True,exist_ok=True)
    cs={c["case"]:c for c in load(a.baseline)}
    with verified(a.baseline,SHA) as z: prior={x["name"]:x["sha256"] for x in json.loads(z.read("mm02c/selected_members.json"))}
    with verified(a.manifest,MANIFEST_SHA) as z:m=json.loads(z.read("mm01/manifest.json"))
    sample=select(m);idx=index();assert set(cs)=={s["case"] for s in sample}
    from RCAEval.e2e.torai import torai
    from RCAEval.e2e.baro import mmbaro
    signal.signal(signal.SIGALRM,timeout_handler)
    reader=RangeZip();prov=[];rows=[]
    with zipfile.ZipFile(reader) as z:
        if len(z.namelist())>4000 or len(set(z.namelist()))!=len(z.namelist()):raise ValueError("Archive inventory")
        for s in sample:
            cid=s["case"];c=cs[cid];system=s["dataset"][-2:]
            ma=re.fullmatch(r"re2(ob|ss|tt)_([A-Za-z0-9.-]+)_([a-z]+)_([0-9]+)",cid)
            if not ma or ma[1].upper()!=system:raise ValueError("Case identity")
            root=str(idx.loc[cid,"root_cause_service"]);anchor=float(idx.loc[cid,"inject_time"])
            if root!=ma[2] or not anchor.is_integer() or c["rows"][c["root"]]["service"]!=root:raise ValueError("Label identity")
            p0=len(prov)
            try:
                clean=load_case(z,dict(case=cid,system=system,scenario=ma[2]+"_"+ma[3],anchor=int(anchor)),prov)
                if any(prior.get(p["name"])!=p["sha256"] for p in prov[p0:]):raise ValueError("Source member changed")
                check_features(clean,c,"clean",system,anchor)
                input_error=None
            except Exception as e:input_error=str(e)[:250]
            for reg in REGIMES:
                row=dict(case=cid,system=system,regime=reg,methods={},feature_match=False)
                try:
                    if input_error:raise ValueError(input_error)
                    d=transform(clean,c,reg);names=check_features(d,c,reg,system,anchor);row["feature_match"]=True
                    for name,fn in (("TORAI",torai),("MS_BARO",mmbaro)):
                        start=time.monotonic()
                        try:
                            np.random.seed(0);signal.alarm(120)
                            inp={k:v.copy(deep=True) if isinstance(v,pd.DataFrame) else v for k,v in d.items()}
                            result=fn(inp,anchor,dataset=("torai-" if name=="TORAI" else "mm-")+system.lower(),dk_select_useful=False,verbose=False)
                            ranks=coarse(result["ranks"],system)
                            row["methods"][name]=dict(status="OK",root_rank=ranks.index(root)+1 if root in ranks else None,ranks=ranks,outside_union=len(set(ranks)-names),seconds=time.monotonic()-start)
                        except Exception as e:
                            row["methods"][name]=dict(status="FAILED",type=type(e).__name__,message=str(e)[:250],seconds=time.monotonic()-start)
                        finally:signal.alarm(0)
                except Exception as e:row["input_error"]=str(e)[:250]
                rows.append(row);save(a.out/"partial.json",rows);save(a.out/"member_hashes.json",prov)
                print(cid,reg,row["feature_match"],{k:v["status"] for k,v in row["methods"].items()},row.get("input_error",""),flush=True)
    e=dict(scope="Development stress only. Time-only grids for absent modalities; official unsupported input exceptions separately counted, not evidence of accuracy superiority. No production robustness claim.",
           expected=90,feature_matches=sum(r["feature_match"] for r in rows),methods={reg:{m:summarize([r for r in rows if r["regime"]==reg],m) for m in METHODS} for reg in REGIMES},rows=rows,range_bytes=reader.received,range_requests=reader.requests,heldout_telemetry_downloaded=0)
    save(a.out/"evidence.json",e)
    print(json.dumps({k:v for k,v in e.items() if k!="rows"},indent=2))
    # Technical completion is separate from official algorithm failures on deliberately missing inputs.
    return 0 if len(rows)==90 and e["feature_matches"]==90 and all(set(r["methods"])==set(METHODS) for r in rows) else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--manifest",type=Path,required=True);p.add_argument("--baseline",type=Path,required=True);p.add_argument("--out",type=Path,required=True);raise SystemExit(main(p.parse_args()))
