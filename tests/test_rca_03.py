import copy
import json
import pytest
from src.baselines.ranking import RankingResult
from src.policies.top1_calibration import Example, Top1Calibrator, calibration_report, select_threshold, validate_context
from scripts.check_top1_calibration import main

def ranking(score=5.,tie=False):
    scores={"a":score,"b":score if tie else 1.}
    return RankingResult(["a","b"],scores,score,score-scores["b"],.1,10)

@pytest.fixture
def context():
    return {"backend":"nsigma","config_sha256":"a"*64,"dataset_version":"synthetic-v1","held_out_system":"ss",
            "cases":{**{f"f{i}":{"role":"fit","group":f"g{i}","system":"ob"} for i in range(12)},
                     "v1":{"role":"threshold","group":"gv1","system":"ob"},
                     "v2":{"role":"threshold","group":"gv2","system":"ob"},
                     "t1":{"role":"test","group":"gt1","system":"ss"},
                     "t2":{"role":"test","group":"gt2","system":"ss"}}}

def fit_examples():
    return [Example(f"f{i}",10,ranking(5.+i),"a" if i>=6 else "b") for i in range(12)]

def test_fitted_roundtrip(context,tmp_path):
    model=Top1Calibrator.fit(fit_examples(),context)
    a,b=model.predict_proba(ranking(5.)),model.predict_proba(ranking(15.))
    assert 0<a<b<1
    path=tmp_path/"model.json"; model.save(path)
    restored=Top1Calibrator.load(path,context)
    assert restored.artifact_sha256==model.artifact_sha256
    assert restored.predict_proba(ranking(15.))==b
    with pytest.raises(FileExistsError): model.save(path)
    assert json.loads(path.read_text())["target"]=="top1_correct"

@pytest.mark.parametrize("mutation",["backend","config_sha256","dataset_version","split","target","coeff","duplicate"])
def test_artifact_mismatch(context,tmp_path,mutation):
    model=Top1Calibrator.fit(fit_examples(),context); path=tmp_path/"model.json"; model.save(path)
    c=copy.deepcopy(context); p=json.loads(path.read_text())
    if mutation in ("backend","dataset_version"): c[mutation]="other"
    elif mutation=="config_sha256": c[mutation]="b"*64
    elif mutation=="split": c["cases"]["f0"]["group"]="changed"
    elif mutation=="target": p["target"]="top3_correct"
    elif mutation=="coeff": p["coef"]=[float("nan"),1,2]
    if mutation=="duplicate": path.write_text('{"schema":1,"schema":2}')
    else: path.write_text(json.dumps(p))
    with pytest.raises(ValueError): Top1Calibrator.load(path,c)

@pytest.mark.parametrize("mode",["test","threshold","single","small","duplicate","invalid_label","conflicting"])
def test_fit_refuses_invalid(context,mode):
    ex=fit_examples()
    if mode=="test": ex.append(Example("t1",10,ranking(),"a"))
    elif mode=="threshold": ex.append(Example("v1",10,ranking(),"a"))
    elif mode=="single": ex=[Example(e.case_id,10,e.ranking,"a") for e in ex]
    elif mode=="small": ex=ex[:5]
    elif mode=="duplicate": ex.append(ex[0])
    elif mode=="invalid_label": ex[0]=Example("f0",10,ranking(),"")
    else: ex.append(Example("f0",20,ranking(),"a"))
    with pytest.raises(ValueError): Top1Calibrator.fit(ex,context)

def test_group_and_loso(context):
    c=copy.deepcopy(context); c["cases"]["v1"]["group"]="g0"
    with pytest.raises(ValueError): validate_context(c)
    c=copy.deepcopy(context); c["cases"]["f0"]["system"]="ss"
    with pytest.raises(ValueError): validate_context(c)

def test_report(context):
    m=Top1Calibrator.fit(fit_examples(),context)
    e=[Example("t1",10,ranking(),"a"),Example("t1",20,ranking(tie=True),"a")]
    r=calibration_report(m,e,context,n_bins=5)
    assert r["eligible"]==1 and r["eligibility_coverage"]==.5 and r["missing_case_ids"]==["t2"]
    assert 0<=r["brier"]<=1 and 0<=r["ece"]<=1 and sum(b["count"] for b in r["bins"])==1
    with pytest.raises(ValueError): m.predict_proba(ranking(tie=True))
    empty=calibration_report(m,[],context); assert empty["brier"] is None and empty["ece"] is None
    with pytest.raises(ValueError): calibration_report(m,fit_examples(),context)

def test_threshold_only(context):
    m=Top1Calibrator.fit(fit_examples(),context)
    ranks={"v1":{10:ranking(15.)},"v2":{10:ranking(5.)}}; labels={"v1":"a","v2":"b"}
    result=select_threshold(m,context,ranks,labels,[10],[0.,1.],.5)
    assert result["selected_theta"]==0. and result["points"][0]["coverage"]==1
    assert select_threshold(m,context,ranks,labels,[10],[1.],0.)["selected_theta"] is None
    with pytest.raises(ValueError): select_threshold(m,context,{"t1":{10:ranking()}},{"t1":"a"},[10],[0.],1.)
    result=select_threshold(m,context,{"v1":ranks["v1"]},labels,[10],[0.],1.,no_alert_deadlines={"v2":60})
    assert result["points"][0]["no_alert"]==1 and result["points"][0]["unconditional_success"]==.5

def test_cli_refusal_and_valid(context,tmp_path,capsys):
    c=tmp_path/"context.json"; c.write_text(json.dumps(context)); p=tmp_path/"model.json"
    with pytest.raises(SystemExit) as e: main(["--context",str(c),"--artifact",str(p)])
    assert e.value.code==2
    Top1Calibrator.fit(fit_examples(),context).save(p)
    assert main(["--context",str(c),"--artifact",str(p)])==0
    assert "artifact_validated" in capsys.readouterr().out
    context["backend"]="other"; c.write_text(json.dumps(context))
    with pytest.raises(SystemExit): main(["--context",str(c),"--artifact",str(p)])
