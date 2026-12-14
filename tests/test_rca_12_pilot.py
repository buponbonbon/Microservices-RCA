import numpy as np
import pandas as pd
import pytest
from scripts.audits.rca_12_pilot import assess, evaluate, load_matrix, replay, scores

def test_pessimistic_ties_and_no_evidence():
    s=np.array([1.,1.,0.]);root=np.array([True,False,False])
    assert assess(s,root)["rank"]==2
    assert not assess(s,root)["top1"]
    assert assess(np.zeros(3),root)["mrr"]==0.
    assert assess(np.ones(12),np.arange(12)==0)["top10_set"] is None

def test_ochiai_method_max():
    ef=np.array([1,2,0]);ep=np.array([0,2,0])
    assert scores(ef,ep,2,np.array([0,0,1]),2)==pytest.approx([2/np.sqrt(8),0.])

def test_matrix_mapping_and_full_replay():
    idx=pd.MultiIndex.from_tuples([("a",1),("a",2),("b",1)])
    tests=[f"t{i:03}" for i in range(60)]
    v=np.zeros((3,60),dtype=int)
    v[0,0]=1;v[1,0]=1;v[2,:]=1
    f=pd.DataFrame(v,index=idx,columns=tests)
    a=evaluate(f,["t000"],["a"])
    assert len(a["runs"])==21 and a["full"]["top1"]
    assert len(a["runs"][0]["trace"])==6
    with pytest.raises(ValueError):load_matrix(f,["missing"],["a"])
    with pytest.raises(ValueError):load_matrix(f,["t000"],["missing"])

def test_unrevealed_mutation():
    X=np.random.default_rng(0).integers(0,2,(60,30)).astype(bool)
    y=np.zeros(60,dtype=bool);y[0]=True
    root=np.arange(30)==0
    order=list(range(60))
    a=replay(X,y,[str(i) for i in order],np.arange(30),root,order)
    X[51:]=~X[51:];y[51:]=True
    assert a==replay(X,y,[str(i) for i in order],np.arange(30),root,order)
