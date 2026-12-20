import pytest
from src.baselines.ranking import RankingResult
from src.policies.decision_policy import ConfidenceCalibrator,no_alert_outcome,run_fixed_window_policy,run_sequential_policy,run_confidence_only_policy
from src.evaluation.metrics import summarize_decisions,paired_unconditional_contrast,risk_coverage_points,summarize_precomputed_resources,brier_score,paired_bootstrap_ci

def rank(top="a",tie=False,zero=False,empty=False):
    s={} if empty else {k:0. if zero else 5. if k==top or tie else 1. for k in ("a","b")}
    order=sorted(s,key=lambda k:(-s[k],k))
    high=s[order[0]] if order else 0.
    return RankingResult(order,s,high,high-(s[order[1]] if len(order)>1 else 0.),.1,0 if empty else 10)

def cal(q=.8):
    c=ConfidenceCalibrator()
    c._fallback_prior=q
    return c

def fixed(cid,r,q=.8,theta=None):
    return run_fixed_window_policy(cid,[10],{10:r},cal(q),10,theta=theta)

def test_mixed_denominators():
    a=[fixed("1",rank()),fixed("2",rank("b")),fixed("3",rank(),theta=.9),no_alert_outcome("4",60)]
    labels=dict.fromkeys(["1","2","3","4"],"a")
    s=summarize_decisions(a,labels)
    assert [s[k] for k in ("stop","correct_stop","wrong_stop","abstain","no_alert")]==[2,1,1,1,1]
    assert [s[k] for k in ("coverage","selective_accuracy","selective_risk","unconditional_success")]==[.5,.5,.5,.25]
    assert a[2].predicted_ranking==[] and a[2].trace[-1].ranked_services==["a","b"]
    assert paired_unconditional_contrast(a,list(reversed(a)),labels)["mean_diff"]==0
    for bad in (a[:-1],a+a[:1]):
        with pytest.raises(ValueError): summarize_decisions(bad,labels)

def test_zero_coverage():
    s=summarize_decisions([no_alert_outcome("x",60)],{"x":"a"})
    assert s["coverage"]==s["unconditional_success"]==0
    assert s["selective_accuracy"] is None and s["selective_risk"] is None
    assert summarize_decisions([],{})["coverage"] is None

@pytest.mark.parametrize("r",[rank(tie=True),rank(zero=True),rank(empty=True)])
def test_no_evidence(r):
    assert fixed("x",r).action=="ABSTAIN"
    o=run_sequential_policy("x",[10],{10:r},cal(1),theta=0)
    assert o.action=="ABSTAIN" and o.predicted_ranking==[] and o.calibrated_confidence==0

def test_comparators_resources():
    g=[10,30]; r={10:rank(),30:rank()}; c=cal()
    early=run_confidence_only_policy("x",g,r,c,.7)
    seq=run_sequential_policy("x",g,r,c,.7,stability_steps=2)
    f=run_fixed_window_policy("x",g,r,c,30,theta=.7)
    assert [o.decision_horizon_sec for o in (early,seq,f)]==[10,30,30]
    assert all(o.predicted_ranking==["a","b"] for o in (early,seq,f))
    assert seq.compute_time_sec==pytest.approx(.2)
    costs=summarize_precomputed_resources([seq],{"x":"a"})
    assert costs["cumulative_prefix_rows"]==20 and costs["actual_online_wall_time_sec"] is None
    points=risk_coverage_points({.7:[early],.9:[fixed("x",rank(),theta=.9)]},{"x":"a"})
    assert [p["coverage"] for p in points]==[1,0]

def test_tie_resets_stability():
    o=run_sequential_policy("x",[10,20,30],{10:rank(),20:rank(tie=True),30:rank()},cal(),stability_steps=2)
    assert o.action=="ABSTAIN"

@pytest.mark.parametrize("grid,ranks",[([],{}),([10,10],{10:rank()}),([30,10],{10:rank(),30:rank()}),([float("nan")],{}),([10],{}),([10],{10:rank(),30:rank()})])
def test_invalid_grid(grid,ranks):
    with pytest.raises(ValueError): run_sequential_policy("x",grid,ranks,cal())

@pytest.mark.parametrize("kwargs",[{"theta":-1},{"theta":float("nan")},{"theta":2},{"min_margin":-1},{"stability_steps":0},{"stability_steps":1.5}])
def test_invalid_parameters(kwargs):
    with pytest.raises(ValueError): run_sequential_policy("x",[10],{10:rank()},cal(),**kwargs)

def test_invalid_confidence_and_scores():
    with pytest.raises(ValueError): fixed("x",rank(),q=float("nan"))
    with pytest.raises(ValueError): fixed("x",RankingResult(["a"],{"a":float("inf")},float("inf"),0,.1,1))

def test_invalid_metrics():
    for p,y in [([.2,.4],[1]),([],[]),([float("nan")],[0]),([1.1],[1]),([.3],[2])]:
        with pytest.raises(ValueError): brier_score(p,y)
    for a,b in [([],[]),([1],[1,2]),([float("nan")],[0])]:
        with pytest.raises(ValueError): paired_bootstrap_ci(a,b)
