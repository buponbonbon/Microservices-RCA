"""Execute predeclared C+ audit on development only."""
import argparse
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path
import tempfile
from dataclasses import replace
from scripts.audits.run_rca_04_development import ROOT,SPLIT,load_dev
from src.data.rcaeval_adapter import scenario_key
from src.replay.causal_gate import detect_causal_alert_onset
from src.replay.first_alert import detect_first_alert,prefix_at
from src.evaluation.matched_deadline import ARMS,DEADLINES,BACKENDS,UPSTREAM,load_baro,evaluate_case,rank_at,summarize,paired

DETECTORS=("legacy","std")
def detect(record,detector):
    if detector=="legacy":
        return detect_causal_alert_onset(record,min_baseline_points=120,z_threshold=6.,
            min_anomalous_cols=2,consecutive_steps=1,baseline_window=120,recent_window=5,exclude_cumulative=True)
    return detect_first_alert(record,scale="std",metric_filter="service",threshold=6.,persistence=3).available_time

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--upstream",required=True,type=Path)
    p.add_argument("--output-dir",required=True,type=Path)
    args=p.parse_args(argv)
    args.output_dir.mkdir(parents=True,exist_ok=False)
    baro=load_baro(args.upstream)
    rows=[]; checks=[]; counts=Counter(); variants=Counter()
    manifest=json.loads(SPLIT.read_text())
    with tempfile.TemporaryDirectory() as stage:
        train,val=load_dev(ROOT/"data/raw/rcaeval",manifest,Path(stage))
        for part,bundles in (("train",train),("validation",val)):
            for i,b in enumerate(bundles):
                r,o=b.record,b.oracle
                variants[Path(b.load_audit.telemetry_path).name if b.load_audit else "unknown"]+=1
                cluster=hashlib.sha256(json.dumps(scenario_key(b)).encode()).hexdigest()[:20]
                for detector in DETECTORS:
                    alert=detect(r,detector)
                    delta=None if alert is None else alert-o.fault_injection_time
                    category="missed" if delta is None else "early" if delta<0 else "exact" if delta==0 else "timely" if delta<=120 else "late"
                    counts[(part,detector,category)]+=1
                    for backend in BACKENDS:
                        for out in evaluate_case(r,o,alert,backend,baro):
                            rows.append({"case_id":r.case_id,"system":r.system_id,"family":o.fault_family,
                                "scenario":cluster,"partition":part,"backend":backend,"detector":detector,
                                "alert_delta":delta,**out})
                if i%25==24: print(f"{part} scored {i+1}/{len(bundles)}",flush=True)
            for system in sorted({b.record.system_id for b in bundles}):
                b=next(x for x in bundles if x.record.system_id==system)
                r=b.record; anchor=b.oracle.fault_injection_time; cut=anchor+30
                prefix=prefix_at(r,cut); mutant=r.telemetry.copy()
                mutant.loc[mutant.event_time>cut,[c for c in mutant if c!="event_time"]]=999999.
                for backend in BACKENDS:
                    x=rank_at(r,anchor,cut,backend,baro)
                    y=rank_at(replace(r,telemetry=prefix),anchor,cut,backend,baro)
                    z=rank_at(replace(r,telemetry=mutant),anchor,cut,backend,baro)
                    checks.append({"case_id":r.case_id,"backend":backend,"pass":x==y==z and x["error"] is None})
    expected={("train","legacy"):[91,0,56,0,3],("train","std"):[36,0,94,3,17],
              ("validation","legacy"):[32,0,18,0,0],("validation","std"):[13,0,27,1,9]}
    assert all([counts[p,d,c] for c in ("early","exact","timely","late","missed")]==v for (p,d),v in expected.items()),"RCA-04 detector evidence mismatch"
    assert len(rows)==200*len(DETECTORS)*len(BACKENDS)*len(DEADLINES)*len(ARMS)
    assert len({(r["case_id"],r["detector"],r["backend"],r["deadline"],r["arm"]) for r in rows})==len(rows)
    # Preserve the validated ledger before aggregate analysis or reporting.
    (args.output_dir/"RCA-04.3_incidents.json").write_text(json.dumps(rows,indent=2,allow_nan=False))
    failures=sum(r["status"]=="EXECUTION_FAILURE" for r in rows)
    def select(detector,backend,d,arm,part=None,system=None,family=None):
        return [r for r in rows if r["detector"]==detector and r["backend"]==backend and r["deadline"]==d and r["arm"]==arm and (part is None or r["partition"]==part) and (system is None or r["system"]==system) and (family is None or r["family"]==family)]
    summary={}; contrasts={}; reversals=[]
    for detector,deadline in itertools.product(DETECTORS,DEADLINES):
        k=f"{detector}/{deadline}"
        summary[k]={}; contrasts[k]={}
        for backend in BACKENDS:
            groups={arm:select(detector,backend,deadline,arm) for arm in ARMS}
            summary[k][backend]={arm:{"overall":summarize(g),
                "by_system":{s:summarize([r for r in g if r["system"]==s]) for s in sorted({r["system"] for r in g})},
                "by_partition":{s:summarize([r for r in g if r["partition"]==s]) for s in ("train","validation")},
                "by_system_family":{s+"/"+f:summarize([r for r in g if r["system"]==s and r["family"]==f]) for s,f in sorted({(r["system"],r["family"]) for r in g})}} for arm,g in groups.items()}
            contrasts[k][backend]={a+"-"+b:paired(groups[a],groups[b]) for a,b in (("H","O"),("O","G"),("G","A"),("A","P"),("H","A"),("O","A"))}
        for a,b in itertools.combinations(BACKENDS,2):
            ds={arm:paired(select(detector,a,deadline,arm),select(detector,b,deadline,arm)) for arm in ARMS}
            for x,y in (("H","A"),("O","A"),("H","P"),("O","P")):
                dx,dy=ds[x]["delta_lower"],ds[y]["delta_lower"]
                if dx*dy<0:
                    reversals.append({"detector":detector,"deadline":deadline,"pair":[a,b],"arms":[x,y],"differences":[dx,dy],
                        "both_abs_ge_5pp":min(abs(dx),abs(dy))>=.05-1e-12,"paired":{x:ds[x],y:ds[y]}})
            contrasts[k][a+"-"+b]=ds
    gap_screen=any(sum(abs(contrasts[f"{d}/120"][b][c]["delta_lower"])>=.10-1e-12 for b in BACKENDS)>=2 for d in DETECTORS for c in ("H-A","O-A"))
    reversal_screen=any(r["deadline"]==120 and r["both_abs_ge_5pp"] for r in reversals)
    invariance=all(c["pass"] for c in checks)
    result={"scientific_gate":"HOLD","development_cases":200,"test_cases_evaluated":0,"upstream_commit":UPSTREAM,
            "data_variant_counts":dict(variants),"ledger_rows":len(rows),"execution_failure_rows":failures,
            "invariance_pass":invariance,"checks":checks,"summary":summary,"contrasts":contrasts,
            "rank_reversals":reversals,"gap_screen":gap_screen,"reversal_screen":reversal_screen,
            "exploratory_signal":"REVIEW" if (gap_screen or reversal_screen) and not failures and invariance else "HOLD",
            "split_sha256":hashlib.sha256(SPLIT.read_bytes()).hexdigest()}
    (args.output_dir/"RCA-04.3_evidence.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    compact={k:{b:{arm:{"success":v["overall"]["success_lower"],"counts":v["overall"]["counts"],"conditional":v["overall"]["conditional_accuracy"]} for arm,v in arms.items()} for b,arms in val.items()} for k,val in summary.items() if k.endswith("/120")}
    print(json.dumps({"scientific_gate":"HOLD","signal":result["exploratory_signal"],"gap_screen":gap_screen,
        "reversal_screen":reversal_screen,"reversals":reversals,"failure_rows":failures,"invariance":invariance,
        "data_variants":dict(variants),"primary_120":compact},indent=2,allow_nan=False))
    return 0 if invariance and not failures else 1

if __name__=="__main__": raise SystemExit(main())
