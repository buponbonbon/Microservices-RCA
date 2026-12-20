"""Ranking metrics and explicit committed diagnostic outcomes."""
from __future__ import annotations
import numpy as np

def accuracy_at_k(ranked_services, root_cause, k):
    if isinstance(k, bool) or not isinstance(k, (int, np.integer)) or k < 1:
        raise ValueError("Invalid k")
    return float(root_cause in ranked_services[:k])

def mrr_score(ranked_services, root_cause):
    return next((1.0/i for i,s in enumerate(ranked_services,1) if s==root_cause),0.0)

def avg_at_5(ranked_services, root_cause):
    return float(np.mean([accuracy_at_k(ranked_services,root_cause,k) for k in range(1,6)]))

def brier_score(probs, outcomes):
    p,y=np.asarray(probs,dtype=float),np.asarray(outcomes,dtype=float)
    if p.ndim != 1 or y.ndim != 1 or p.shape != y.shape or not p.size or not np.isfinite(p).all() or not np.isin(y,[0,1]).all() or not ((p>=0)&(p<=1)).all():
        raise ValueError("Invalid probabilities or outcomes")
    return float(np.mean((p-y)**2))

def paired_bootstrap_ci(values_a, values_b, n_resamples=1000, confidence=.95, seed=42):
    a,b=np.asarray(values_a,dtype=float),np.asarray(values_b,dtype=float)
    if a.ndim!=1 or b.ndim!=1 or a.shape!=b.shape or not a.size or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Invalid paired arrays")
    if isinstance(n_resamples,bool) or not isinstance(n_resamples,(int,np.integer)) or n_resamples<1 or not 0<confidence<1:
        raise ValueError("Invalid bootstrap settings")
    diffs=a-b
    rng=np.random.default_rng(seed)
    boot_means=np.array([np.mean(diffs[rng.integers(0,len(a),size=len(a))]) for _ in range(n_resamples)])
    alpha=(1-confidence)/2
    return {"mean_diff":float(np.mean(diffs)),"ci_low":float(np.quantile(boot_means,alpha)),"ci_high":float(np.quantile(boot_means,1-alpha))}

def summarize_latency(latencies):
    a=np.asarray(latencies,dtype=float)
    if a.ndim!=1 or not np.isfinite(a).all() or (a<0).any():
        raise ValueError("Invalid latency")
    return {"p50":float(np.percentile(a,50)),"p95":float(np.percentile(a,95)),"mean":float(np.mean(a))} if a.size else {"p50":None,"p95":None,"mean":None}

def _rows(outcomes, labels):
    rows={}
    for o in outcomes:
        if o.case_id in rows or o.case_id not in labels:
            raise ValueError("Duplicate or unknown outcome ID")
        if o.action not in {"STOP","ABSTAIN","NO_ALERT"} or bool(o.predicted_ranking)!=(o.action=="STOP"):
            raise ValueError("Only STOP carries a committed ranking")
        rows[o.case_id]=(o,int(o.action=="STOP" and o.predicted_ranking[0]==labels[o.case_id]))
    if set(rows)!=set(labels):
        raise ValueError("Incomplete outcome cohort")
    return rows

def summarize_decisions(outcomes,labels):
    rows=_rows(outcomes,labels)
    n=len(rows)
    stops=sum(o.action=="STOP" for o,_ in rows.values())
    correct=sum(c for _,c in rows.values())
    selective=correct/stops if stops else None
    return {"n":n,"stop":stops,"correct_stop":correct,"wrong_stop":stops-correct,
            "abstain":sum(o.action=="ABSTAIN" for o,_ in rows.values()),
            "no_alert":sum(o.action=="NO_ALERT" for o,_ in rows.values()),
            "coverage":stops/n if n else None,"selective_accuracy":selective,
            "selective_risk":1-selective if selective is not None else None,
            "unconditional_success":correct/n if n else None}

def paired_unconditional_contrast(a,b,labels,**bootstrap):
    aa,bb=_rows(a,labels),_rows(b,labels)
    ids=sorted(labels)
    return paired_bootstrap_ci([aa[i][1] for i in ids],[bb[i][1] for i in ids],**bootstrap)

def risk_coverage_points(policy_outcomes_by_threshold,labels):
    """Thresholds frozen on development; no tuning on test."""
    points=[]
    for theta,outcomes in sorted(policy_outcomes_by_threshold.items()):
        if not np.isfinite(theta) or not 0<=theta<=1:
            raise ValueError("Invalid threshold")
        points.append({"threshold":float(theta),**summarize_decisions(outcomes,labels)})
    return points

def summarize_precomputed_resources(outcomes,labels):
    values=[o for o,_ in _rows(outcomes,labels).values()]
    alerted=[o for o in values if o.action!="NO_ALERT"]
    return {"execution_mode":"precomputed_offline",
            "alert_relative_horizon_sec":summarize_latency([o.decision_horizon_sec for o in alerted]),
            "no_alert_deadline_sec":summarize_latency([o.decision_horizon_sec for o in values if o.action=="NO_ALERT"]),
            "visited_ranking_compute_sec":summarize_latency([o.compute_time_sec for o in alerted]),
            "cumulative_prefix_rows":sum(s.records_processed for o in values for s in o.trace),
            "unique_row_visits":None,"actual_online_wall_time_sec":None}
