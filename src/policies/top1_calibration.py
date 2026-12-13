"""Top-1 reliability calibration for eligible causal rankings.

Caller supplies audited partition membership and causal rankings. This module
enforces partition boundaries, not upstream telemetry causality.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import warnings
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.exceptions import ConvergenceWarning
from src.baselines.ranking import RankingResult
from src.policies.decision_policy import (
    _eligible, no_alert_outcome, run_fixed_window_policy,
    run_sequential_policy, run_confidence_only_policy,
)
from src.evaluation.metrics import brier_score, summarize_decisions

SCHEMA = "rca-top1-calibration/1"
FEATURES = ("log1p_top_score", "log1p_margin", "log1p_records")
ROLES = {"fit", "threshold", "test"}
HEX = re.compile(r"^[0-9a-f]{64}$")


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def _nonempty(x):
    return isinstance(x,str) and bool(x.strip())


def _prob(x):
    if type(x) not in (int,float) or not np.isfinite(x) or not 0<=x<=1:
        raise ValueError("Invalid probability or threshold")
    return float(x)


def validate_context(context):
    required={"backend","config_sha256","dataset_version","held_out_system","cases"}
    if not isinstance(context,dict) or set(context)!=required:
        raise ValueError("Invalid calibration context")
    if not all(_nonempty(context[k]) for k in ("backend","dataset_version","config_sha256")) or not HEX.fullmatch(context["config_sha256"]):
        raise ValueError("Missing backend, dataset or configuration identity")
    held=context["held_out_system"]
    if held is not None and not _nonempty(held):
        raise ValueError("Invalid held-out system")
    cases=context["cases"]
    if not isinstance(cases,dict) or not cases:
        raise ValueError("Missing audited split")
    groups,roles={},set()
    for cid,row in cases.items():
        if not _nonempty(cid) or not isinstance(row,dict) or set(row)!={"role","group","system"}:
            raise ValueError("Invalid case manifest")
        role,group,system=row["role"],row["group"],row["system"]
        if not _nonempty(role) or role not in ROLES or not _nonempty(group) or not _nonempty(system):
            raise ValueError("Invalid split metadata")
        key=(system,group)
        if key in groups and groups[key]!=role:
            raise ValueError("Scenario group crosses partitions")
        groups[key]=role
        if held is not None and (system==held)!=(role=="test"):
            raise ValueError("LOSO target-system contamination or mixed held-out test")
        roles.add(role)
    if roles!=ROLES:
        raise ValueError("All three partitions must be nonempty")
    return digest(context)


def _vector(r):
    return np.log1p(np.array([r.top_score,r.margin,r.records_processed],dtype=float))


@dataclass(frozen=True)
class Example:
    case_id: str
    horizon_sec: float
    ranking: RankingResult
    root_cause: str


def _prepare(examples,context,role):
    validate_context(context)
    seen,roots,selected=set(),{},[]
    total=0
    for e in examples:
        if e.case_id not in context["cases"] or context["cases"][e.case_id]["role"]!=role:
            raise ValueError("Example outside permitted partition")
        if type(e.horizon_sec) not in (int,float) or not np.isfinite(e.horizon_sec) or e.horizon_sec<0 or not _nonempty(e.root_cause):
            raise ValueError("Invalid horizon or label")
        key=(e.case_id,float(e.horizon_sec))
        if key in seen or (e.case_id in roots and roots[e.case_id]!=e.root_cause):
            raise ValueError("Duplicate observation or conflicting label")
        seen.add(key)
        roots[e.case_id]=e.root_cause
        total+=1
        if _eligible(e.ranking):
            selected.append(e)
    return selected,total,sorted(roots)


class Top1Calibrator:
    """Versioned numeric JSON; no fallback masquerading as calibration."""
    def __init__(self,payload,context):
        expected=validate_context(context)
        keys={"schema","target","features","context_sha256","backend","config_sha256","dataset_version","held_out_system","fit_case_ids","fit_observed_case_ids","fit_observations","eligible_observations","coef","intercept"}
        if not isinstance(payload,dict) or set(payload)!=keys or payload["schema"]!=SCHEMA or payload["target"]!="top1_correct" or payload["features"]!=list(FEATURES):
            raise ValueError("Unsupported calibration artifact")
        for k in ("backend","config_sha256","dataset_version","held_out_system"):
            if payload[k]!=context[k]:
                raise ValueError(f"Calibration {k} mismatch")
        if payload["context_sha256"]!=expected:
            raise ValueError("Calibration split/context mismatch")
        ids,observed=payload["fit_case_ids"],payload["fit_observed_case_ids"]
        for seq in (ids,observed):
            if not isinstance(seq,list) or not all(_nonempty(i) for i in seq) or seq!=sorted(set(seq)) or any(i not in context["cases"] or context["cases"][i]["role"]!="fit" for i in seq):
                raise ValueError("Invalid fit provenance")
        n,m=payload["fit_observations"],payload["eligible_observations"]
        if len(ids)<10 or not set(ids)<=set(observed) or type(n)!=int or type(m)!=int or not len(ids)<=m<=n or n<len(observed):
            raise ValueError("Invalid observation counts")
        coeff,intercept=payload["coef"],payload["intercept"]
        if not isinstance(coeff,list) or len(coeff)!=len(FEATURES) or any(type(x) not in (int,float) or not np.isfinite(x) for x in [*coeff,intercept]):
            raise ValueError("Invalid finite parameters")
        self._payload=json.loads(json.dumps(payload,allow_nan=False))
        self._coef=np.asarray(coeff,dtype=float)
        self._intercept=float(intercept)
        self.context_sha256=expected

    @classmethod
    def fit(cls,examples,context):
        eligible,total,observed=_prepare(examples,context,"fit")
        ids=sorted({e.case_id for e in eligible})
        y=np.array([int(e.ranking.ranked_services[0]==e.root_cause) for e in eligible])
        # Minimum incident count is a technical guard, not scientific sufficiency.
        if len(ids)<10 or len(np.unique(y))<2:
            raise ValueError("Insufficient eligible cases or single-class fit; no calibrated model")
        counts={cid:sum(e.case_id==cid for e in eligible) for cid in ids}
        weights=np.array([1/counts[e.case_id] for e in eligible])
        model=LogisticRegression(C=1.0,solver="lbfgs",max_iter=1000)
        with warnings.catch_warnings():
            warnings.simplefilter("error",ConvergenceWarning)
            model.fit(np.stack([_vector(e.ranking) for e in eligible]),y,sample_weight=weights)
        payload={"schema":SCHEMA,"target":"top1_correct","features":list(FEATURES),
                 "context_sha256":validate_context(context),
                 **{k:context[k] for k in ("backend","config_sha256","dataset_version","held_out_system")},
                 "fit_case_ids":ids,"fit_observed_case_ids":observed,
                 "fit_observations":total,"eligible_observations":len(eligible),
                 "coef":model.coef_[0].tolist(),"intercept":float(model.intercept_[0])}
        return cls(payload,context)

    @property
    def artifact_sha256(self):
        return digest(self._payload)

    def predict_proba(self,ranking):
        if not _eligible(ranking):
            raise ValueError("No unique evidence: probability unavailable")
        z=float(np.dot(self._coef,_vector(ranking))+self._intercept)
        if not np.isfinite(z):
            raise ValueError("Nonfinite logit")
        return float(np.exp(-np.logaddexp(0.,-z)))

    def save(self,path):
        with Path(path).open("x",encoding="utf-8") as f:
            json.dump(self._payload,f,sort_keys=True,indent=2,allow_nan=False)

    @classmethod
    def load(cls,path,context):
        def strict(pairs):
            out={}
            for k,v in pairs:
                if k in out: raise ValueError("Duplicate JSON key")
                out[k]=v
            return out
        with Path(path).open(encoding="utf-8") as f:
            payload=json.load(f,object_pairs_hook=strict)
        return cls(payload,context)


def calibration_report(model,examples,context,role="test",n_bins=10):
    """Observation-level Top-1 reliability; equal-width bins, final includes 1.

    Correlated windows are not independent inference units. Missing cases
    are explicitly counted, and these metrics are not committed accuracy.
    """
    if model.context_sha256!=validate_context(context):
        raise ValueError("Model/context mismatch")
    if role not in {"threshold","test"} or type(n_bins)!=int or not 1<=n_bins<=100:
        raise ValueError("Invalid report partition or bin count")
    eligible,n,observed=_prepare(examples,context,role)
    expected={cid for cid,row in context["cases"].items() if row["role"]==role}
    p=np.array([model.predict_proba(e.ranking) for e in eligible])
    y=np.array([int(e.ranking.ranked_services[0]==e.root_cause) for e in eligible])
    bins,ece=[],0.
    for i in range(n_bins):
        mask=(p>=i/n_bins)&((p<(i+1)/n_bins) if i<n_bins-1 else (p<=1))
        k=int(mask.sum())
        q,a=(float(p[mask].mean()),float(y[mask].mean())) if k else (None,None)
        if k: ece+=k/len(eligible)*abs(q-a)
        bins.append({"left":i/n_bins,"right":(i+1)/n_bins,"count":k,"mean_confidence":q,"accuracy":a})
    return {"target":"top1_correct","unit":"eligible_ranking_observation","partition":role,
            "expected_cases":len(expected),"observed_cases":len(observed),"missing_case_ids":sorted(expected-set(observed)),
            "observations":n,"eligible":len(eligible),"eligibility_coverage":len(eligible)/n if n else None,
            "brier":brier_score(p.tolist(),y.tolist()) if len(eligible) else None,
            "ece":ece if len(eligible) else None,"bins":bins}


def select_threshold(model,context,rankings_by_case,labels,horizons,thresholds,risk_cap,
                     policy="confidence_only",min_margin=0.,stability_steps=1,no_alert_deadlines=None):
    """Maximize development coverage under predeclared empirical risk cap.

    No feasible committed diagnosis returns None; no test guarantee.
    """
    if model.context_sha256!=validate_context(context):
        raise ValueError("Model/context mismatch")
    cap=_prob(risk_cap)
    if policy not in {"confidence_only","sequential","fixed_selective"}:
        raise ValueError("Invalid policy")
    if not horizons or any(type(h) not in (int,float) or not np.isfinite(h) or h<0 for h in horizons) or list(horizons)!=sorted(set(horizons)):
        raise ValueError("Invalid horizon grid")
    deadlines={} if no_alert_deadlines is None else no_alert_deadlines
    expected={cid for cid,row in context["cases"].items() if row["role"]=="threshold"}
    if set(labels)!=expected or set(rankings_by_case)&set(deadlines) or (set(rankings_by_case)|set(deadlines))!=expected or not all(_nonempty(x) for x in labels.values()):
        raise ValueError("Must cover exactly the threshold partition")
    if not thresholds:
        raise ValueError("No candidate thresholds")
    points=[]
    for theta in sorted({_prob(t) for t in thresholds}):
        outcomes=[no_alert_outcome(cid,d) for cid,d in sorted(deadlines.items())]
        for cid,ranks in sorted(rankings_by_case.items()):
            if policy=="fixed_selective":
                out=run_fixed_window_policy(cid,horizons,ranks,model,horizons[-1],theta=theta)
            elif policy=="sequential":
                out=run_sequential_policy(cid,horizons,ranks,model,theta=theta,min_margin=min_margin,stability_steps=stability_steps)
            else:
                out=run_confidence_only_policy(cid,horizons,ranks,model,theta=theta)
            outcomes.append(out)
        points.append({"theta":theta,**summarize_decisions(outcomes,labels)})
    feasible=[p for p in points if p["selective_risk"] is not None and p["selective_risk"]<=cap]
    best=max(feasible,key=lambda p:(p["coverage"],-p["selective_risk"],p["theta"])) if feasible else None
    return {"partition":"threshold","context_sha256":model.context_sha256,"model_sha256":model.artifact_sha256,
            "policy":policy,"horizons":list(horizons),"min_margin":min_margin,"stability_steps":stability_steps,
            "risk_cap":cap,"selected_theta":best["theta"] if best else None,"points":points}
