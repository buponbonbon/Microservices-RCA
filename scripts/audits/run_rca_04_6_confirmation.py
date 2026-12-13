"""Frozen cross-system confirmation on RE1-TT only; never read OB/SS test files."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import hashlib
import itertools
import json
from pathlib import Path
import shutil
import tempfile
import zipfile
import numpy as np
from scripts.audits.run_rca_04_4_schema import acquire,safe_name,MAX_ENTRIES,MAX_MEMBER,MAX_TOTAL
from scripts.audits.run_rca_04_3_matched_deadline import detect,DETECTORS
from src.data.rcaeval_adapter import load_rcaeval_suite,_case_names,_parse_oracle_labels,anonymize_case_id,scenario_key
from src.evaluation.matched_deadline import ARMS,DEADLINES,BACKENDS,UPSTREAM,load_baro,evaluate_case,rank_at,summarize,paired
from src.replay.first_alert import prefix_at

ARCHIVE_SHA="2b33b7ab07198e0d69f229e697bfcef794a656e8db73a1d732142effde17c595"
IDS_SHA="da5eceb80bf5de6dedd2b2c54f19626370e295829e9f5c95aedc2e5afcb684d0"
N=125
FAMILIES=("cpu","delay","disk","loss","mem")
REPS=10000
SEED=43
ALPHA=.05/3
MARGIN=.10

def write(out,name,payload):
    p=out/name; tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload,indent=2,allow_nan=False)+"\n")
    tmp.replace(p)

def inventory(z,expected=N,ids_sha=IDS_SHA):
    infos=z.infolist()
    if len(infos)>MAX_ENTRIES or sum(i.file_size for i in infos)>MAX_TOTAL: raise ValueError("Archive bounds")
    cases=defaultdict(dict)
    for i in infos:
        p=safe_name(i.filename)
        if i.file_size>MAX_MEMBER or (i.external_attr>>16)&0o170000==0o120000: raise ValueError("Unsafe member")
        if i.is_dir() or p.name not in ("data.csv","inject_time.txt","simple_data.csv"): continue
        if p.name in cases[p.parent]: raise ValueError("Duplicate member")
        cases[p.parent][p.name]=i
    result={}
    for folder,files in cases.items():
        if not {"data.csv","inject_time.txt"}<=files.keys(): raise ValueError("Missing raw/label")
        raw,scenario=_case_names(Path(str(folder)))
        root,family=_parse_oracle_labels(scenario)
        cid=anonymize_case_id(raw,"train_ticket","RE1-TT")
        if cid in result: raise ValueError("Duplicate incident")
        result[cid]=(folder,files,root,family)
    ids=sorted(result)
    fingerprint=hashlib.sha256(("\n".join(ids)+"\n").encode()).hexdigest()
    if len(ids)!=expected or fingerprint!=ids_sha: raise ValueError("Frozen cohort mismatch")
    clusters=Counter((x[2],x[3]) for x in result.values())
    if expected==N and (len(clusters)!=25 or set(clusters.values())!={5} or Counter(x[3] for x in result.values())!=Counter({f:25 for f in FAMILIES})):
        raise ValueError("Scenario/family mismatch")
    return result

def load_one(z,entry,cid,stage):
    folder,files,root,family=entry
    # Use only raw CSV and oracle timestamp. Never stage simple_data.csv.
    dest=stage/Path(str(folder));dest.mkdir(parents=True)
    for name in ("data.csv","inject_time.txt"):
        with z.open(files[name]) as source,(dest/name).open("xb") as target: shutil.copyfileobj(source,target)
    try:
        bs,failed=load_rcaeval_suite(stage,"RE1-TT")
        if failed or len(bs)!=1: raise ValueError("Raw loader failed")
        b=bs[0];r,o=b.record,b.oracle;t=r.telemetry.event_time.to_numpy()
        if r.case_id!=cid or r.system_id!="train_ticket" or (o.root_cause_service,o.fault_family)!=(root,family):
            raise ValueError("Identity mismatch")
        if Path(b.load_audit.telemetry_path).name!="data.csv" or len(r.candidate_services)!=65 or root not in r.candidate_services:
            raise ValueError("Raw candidate contract")
        if len(t)<2 or not np.isfinite(t).all() or not (np.diff(t)>0).all() or o.fault_injection_time-t.min()<120 or t.max()-o.fault_injection_time<120 or (t<o.fault_injection_time).sum()<65:
            raise ValueError("Timestamp contract")
        return b
    finally:
        shutil.rmtree(stage)

def primary_contrast(a,b):
    aa={r["case_id"]:r for r in a};bb={r["case_id"]:r for r in b}
    if len(aa)!=len(a) or len(bb)!=len(b) or aa.keys()!=bb.keys() or not aa: raise ValueError("Unmatched cohort")
    groups=defaultdict(list)
    for cid in sorted(aa):
        x,y=aa[cid],bb[cid]
        if (x["system"],x["scenario"])!=(y["system"],y["scenario"]): raise ValueError("Mismatched cluster")
        groups[(x["system"],x["scenario"])].append(int(x["status"]=="CORRECT")-int(y["status"]=="CORRECT"))
    rng=np.random.default_rng(SEED); total=np.zeros(REPS);size=np.zeros(REPS)
    for system in sorted({k[0] for k in groups}):
        g=[groups[k] for k in sorted(groups) if k[0]==system]
        s=np.array([sum(v) for v in g]);n=np.array([len(v) for v in g])
        draws=rng.integers(0,len(g),size=(REPS,len(g)))
        total+=s[draws].sum(axis=1);size+=n[draws].sum(axis=1)
    ci=np.quantile(total/size,[ALPHA/2,1-ALPHA/2]).tolist()
    sa,sb=summarize(a),summarize(b)
    delta=sa["success_lower"]-sb["success_lower"]
    bounds=[sa["success_lower"]-sb["success_upper"],sa["success_upper"]-sb["success_lower"]]
    sign="positive" if delta>0 else "negative" if delta<0 else "zero"
    screen=abs(delta)>=MARGIN-1e-12 and (ci[0]>0 or ci[1]<0)
    return {"delta":delta,"ci98_333":ci,"censor_bounds":bounds,"sign":sign,"meets_prespecified_screen":bool(screen),
        "interval_beyond_practical_margin":bool(ci[0]>MARGIN or ci[1]<-MARGIN),
        "scenario_weighted_delta":float(np.mean([np.mean(v) for v in groups.values()])),
        "n":len(a),"clusters":len(groups),"bootstrap_reps":REPS,"seed":SEED}

def aggregate(rows,expected=N):
    key=lambda r:(r["case_id"],r["detector"],r["backend"],r["deadline"],r["arm"])
    if len(rows)!=expected*90 or len({key(r) for r in rows})!=len(rows): raise ValueError("Incomplete/duplicate ledger")
    ids={r["case_id"] for r in rows}
    if len(ids)!=expected or {r["system"] for r in rows}!={"train_ticket"}: raise ValueError("Cohort ledger mismatch")
    by=defaultdict(list)
    for r in rows: by[(r["detector"],r["deadline"],r["backend"],r["arm"])].append(r)
    summary={};contrasts={};reversals=[]
    for detector,deadline in itertools.product(DETECTORS,DEADLINES):
        k=f"{detector}/{deadline}";summary[k]={};contrasts[k]={}
        for backend in BACKENDS:
            g={arm:by[detector,deadline,backend,arm] for arm in ARMS}
            if any({r["case_id"] for r in v}!=ids for v in g.values()): raise ValueError("Unmatched arm")
            summary[k][backend]={arm:{"overall":summarize(v),"by_family":{f:summarize([r for r in v if r["family"]==f]) for f in sorted({r["family"] for r in v})}} for arm,v in g.items()}
            contrasts[k][backend]={x+"-"+y:paired(g[x],g[y]) for x,y in (("H","O"),("O","G"),("G","A"),("A","P"),("O","A"),("H","A"))}
        for left,right in itertools.combinations(BACKENDS,2):
            d={arm:paired(by[detector,deadline,left,arm],by[detector,deadline,right,arm]) for arm in ARMS}
            for x,y in (("H","A"),("O","A"),("H","P"),("O","P")):
                dx,dy=d[x]["delta_lower"],d[y]["delta_lower"]
                if dx*dy<0: reversals.append({"detector":detector,"deadline":deadline,"pair":[left,right],"arms":[x,y],"differences":[dx,dy],"both_abs_ge_5pp":min(abs(dx),abs(dy))>=.05-1e-12})
            contrasts[k][left+"-"+right]=d
    primary={b:primary_contrast(by["std",120,b,"O"],by["std",120,b,"A"]) for b in BACKENDS}
    qualifying=[b for b,v in primary.items() if v["meets_prespecified_screen"]]
    positive=[b for b in qualifying if primary[b]["sign"]=="positive"]
    negative=[b for b in qualifying if primary[b]["sign"]=="negative"]
    failure=sum(r["status"]=="EXECUTION_FAILURE" for r in rows)
    if failure: decision="TECHNICAL_HOLD"
    elif len(positive)>=2: decision="POSITIVE_GAP_REPLICATION_SCREEN"
    elif len(qualifying)>=2: decision="MAGNITUDE_SCREEN_ONLY_DIRECTION_DIFFERS"
    elif sum(v["ci98_333"][0]>-MARGIN and v["ci98_333"][1]<MARGIN for v in primary.values())>=2: decision="SMALL_EFFECT_EVIDENCE_SCREEN_NOT_MET"
    else: decision="SCREEN_NOT_MET_INCONCLUSIVE"
    return {"n":len(ids),"ledger_rows":len(rows),"execution_failure_rows":failure,"primary":primary,
        "qualifying":qualifying,"positive_qualifying":positive,"negative_qualifying":negative,
        "magnitude_screen":len(qualifying)>=2,"positive_replication_screen":len(positive)>=2,
        "cross_system_decision":decision,"summary":summary,"secondary_contrasts":contrasts,"rank_reversals_descriptive":reversals,
        "censored_rows":sum(r["status"]=="CENSORED" for r in rows)}

def checks_for(b,baro):
    r,o=b.record,b.oracle;out=[]
    for d in DETECTORS:
        a=detect(r,d)
        # Full-length warmup parameters remain fixed at the earliest possible legacy alert.
        cut=a if a is not None else float(r.telemetry.event_time.iloc[len(r.telemetry)//2])
        prefix=prefix_at(r,cut);m=r.telemetry.copy()
        m.loc[m.event_time>cut,[c for c in m if c!="event_time"]]=999999.
        x=detect(replace(r,telemetry=prefix),d);y=detect(replace(r,telemetry=m),d)
        out.append({"case_id":r.case_id,"component":d,"pass":x==a and (y==a if a is not None else y is None or y>cut)})
    anchor=o.fault_injection_time;cut=anchor+30;prefix=prefix_at(r,cut);m=r.telemetry.copy()
    m.loc[m.event_time>cut,[c for c in m if c!="event_time"]]=999999.
    for backend in BACKENDS:
        x=rank_at(r,anchor,cut,backend,baro);y=rank_at(replace(r,telemetry=prefix),anchor,cut,backend,baro)
        z=rank_at(replace(r,telemetry=m),anchor,cut,backend,baro)
        out.append({"case_id":r.case_id,"component":backend,"pass":x==y==z and x["error"] is None})
    return out

def synthetic_upstream_check(baro):
    import pandas as pd
    from src.data.rcaeval_adapter import IncidentRecord,IncidentOracle,IncidentBundle
    t=np.arange(401,dtype=float); x=1.+.1*np.sin(t);x[t>=200]+=10.
    y=1.+.1*np.cos(t);y[t>=200]+=7.
    r=IncidentRecord("synthetic","train_ticket",pd.DataFrame({"event_time":t,"a_cpu":x,"b_mem":y}),("a","b"))
    o=IncidentOracle("synthetic","train_ticket","cpu","a",200.)
    b=IncidentBundle(r,o)
    checks=checks_for(b,baro)
    assert all(v["pass"] for v in checks),checks
    for backend in BACKENDS:
        result=evaluate_case(r,o,205.,backend,baro)
        assert len(result)==15 and not any(v["status"]=="EXECUTION_FAILURE" for v in result)
    return checks

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--upstream",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args(argv);out=args.output;out.mkdir(parents=True,exist_ok=False)
    baro=load_baro(args.upstream)
    write(out,"synthetic_checks.json",synthetic_upstream_check(baro))
    rows=[];checks=[];alerts=Counter()
    with tempfile.TemporaryDirectory() as temp:
        temp=Path(temp);archive=temp/"tt.zip";prov=acquire("tt",archive)
        if prov["sha256"]!=ARCHIVE_SHA: raise ValueError("Frozen archive SHA mismatch")
        with zipfile.ZipFile(archive) as z:
            cases=inventory(z)
            write(out,"frozen_cohort.json",{"archive":prov,"case_ids":sorted(cases),"ids_sha256":IDS_SHA,"raw_only":True,"scenario_count":25})
            with (out/"RCA-04.6_partial_ledger.jsonl").open("x") as ledger:
                for i,cid in enumerate(sorted(cases)):
                    b=load_one(z,cases[cid],cid,temp/"stage")
                    r,o=b.record,b.oracle
                    cluster=hashlib.sha256(json.dumps(scenario_key(b)).encode()).hexdigest()[:20]
                    if i<2: checks.extend(checks_for(b,baro))
                    new=[]
                    for detector in DETECTORS:
                        alert=detect(r,detector);delta=None if alert is None else alert-o.fault_injection_time
                        category="missed" if delta is None else "early" if delta<0 else "exact" if delta==0 else "timely" if delta<=120 else "late"
                        alerts[detector,category]+=1
                        for backend in BACKENDS:
                            for v in evaluate_case(r,o,alert,backend,baro):
                                new.append({"case_id":cid,"system":r.system_id,"scenario":cluster,"family":o.fault_family,
                                    "detector":detector,"backend":backend,"alert_delta":delta,**v})
                    rows.extend(new)
                    for v in new: ledger.write(json.dumps(v,allow_nan=False)+"\n")
                    ledger.flush()
                    if (i+1)%25==0: print(f"TT evaluated {i+1}/{N}",flush=True)
    write(out,"RCA-04.6_incidents.json",rows)
    e=aggregate(rows);ok=all(v["pass"] for v in checks)
    e.update({"scientific_gate":"HOLD","scope":"RCAEval cross-system confirmation only; not independent external benchmark",
        "original_ob_ss_test_cases_evaluated":0,"tt_cases_evaluated":N,"upstream_commit":UPSTREAM,"invariance_pass":ok,"checks":checks,
        "alert_categories":{d:{c:alerts[d,c] for c in ("early","exact","timely","late","missed")} for d in DETECTORS}})
    if not ok: e["cross_system_decision"]="TECHNICAL_HOLD"
    write(out,"RCA-04.6_evidence.json",e)
    print(json.dumps({k:e[k] for k in ("scientific_gate","cross_system_decision","primary","qualifying","positive_qualifying","magnitude_screen","positive_replication_screen","execution_failure_rows","censored_rows","invariance_pass","alert_categories")},indent=2))
    print(json.dumps({"primary_120_summary":e["summary"]["std/120"]},indent=2))
    return int(bool(e["execution_failure_rows"]) or not ok)
if __name__=="__main__": raise SystemExit(main())
