"""Second and last train-only round, controlled boosted ranker comparisons."""
import sys,json,time,pickle,resource
from pathlib import Path
import numpy as np
from scripts.audits.mm_03d import (folds,design,normalize,rank,SEEDS,REGIMES,
                                     HistGradientBoostingClassifier,verify)

MODES=['B_M','B_ML','B_MT','MARGIN','LAG','REV','AUG','AUG_REV','B_CHECK']

def margin(v):
    # Largest competing service, excluding self even when two services tie.
    best,second=np.sort(v)[-2:][::-1]
    return v-np.where(v==best,second,best)

def interactions(v):
    # v has no labels, service identifiers, clock origins or injected metadata.
    bins=normalize(v[:,:,10:14])
    b=np.stack([bins[:,0],bins[:,1],bins[:,2:].max(axis=1)],axis=1)
    e=b.max(axis=2)
    total=e.sum(axis=1)
    full=margin(total)
    delta=[];lag=[]
    for j in range(3):
        rest=total-e[:,j]
        delta.append(full-margin(rest))
        # Average over joint leaders in case of a tie, excluding self.
        peers=b.sum(axis=1)-b[:,j]
        scores=np.broadcast_to(rest,(len(rest),len(rest))).copy()
        np.fill_diagonal(scores,-np.inf)
        winners=scores==scores.max(axis=1,keepdims=True)
        rival=(winners@peers)/winners.sum(axis=1,keepdims=True)
        u=b[:,j,:]
        lag.append((u[:,:-1]*rival[:,1:]-u[:,1:]*rival[:,:-1]).mean(axis=1))
    return np.stack(delta,axis=1),np.stack(lag,axis=1)

def make(f,mode):
    x=design(f,'BOOST')[0]
    idx={'B_M':[0],'B_ML':[0,1],'B_MT':[0,2]}.get(mode,[0,1,2])
    a=x[:,idx,:].reshape(len(x),-1)
    v=np.array(list(f.values()))
    mask=np.c_[v[:,0,0],v[:,1,0],v[:,2:,0].max(axis=1)][:,idx].any(axis=1)
    if mode in ('MARGIN','LAG','REV','AUG_REV'):
        d,l=interactions(v)
        if mode!='LAG': a=np.c_[a,d]
        if mode!='MARGIN': a=np.c_[a,l]
    return a,mask

def run(folder,out):
    cases,records,_,_=verify(folder)
    fold=folds(cases)
    fits=[];ledger=[]
    start=time.monotonic()
    ref=json.loads((out/'rankers.json').read_text())
    prior={(r['case'],r['regime']):r['rank'] for r in ref['ledger'] if r['mode']=='BOOST'}
    for mode in MODES:
        cache={}
        for c,r in records.items():
            for reg,run in r['runs'].items():
                f=run['features']
                x,mask=make(f,mode)
                root=list(f).index(c.split('_')[1])
                cache[c,reg]=(x,mask,root)
        training=REGIMES if mode.startswith('AUG') else ['clean']
        for k in range(5):
            train=[c for c in sorted(cases) if fold[c]!=k and (c,'clean') in cache]
            dev=[c for c in sorted(cases) if fold[c]==k]
            assert {cases[c]['group_hash'] for c in train}.isdisjoint(cases[c]['group_hash'] for c in dev)
            xs=[];ys=[];ws=[]
            for c in train:
                for g in training:
                    a,mask,y=cache[c,g]
                    target=np.arange(len(a))==y
                    assert mask[y]
                    xs.append(a)
                    ys.append(target)
                    ws.append(np.where(target,.5,.5/(len(a)-1))/len(training))
            assert np.isclose(np.concatenate(ws).sum(),len(train))
            preds=[]
            valid=[(c,g) for c in dev for g in REGIMES]
            vx=np.vstack([cache[cg][0] for cg in valid])
            lengths=np.cumsum([len(cache[cg][0]) for cg in valid])
            for seed in SEEDS:
                t=time.monotonic()
                clf=HistGradientBoostingClassifier(max_iter=60,max_depth=3,learning_rate=.08,l2_regularization=1,
                            min_samples_leaf=8,early_stopping=False,random_state=seed)
                clf.fit(np.vstack(xs),np.concatenate(ys),sample_weight=np.concatenate(ws))
                fits.append(dict(mode=mode,fold=k,seed=seed,seconds=time.monotonic()-t,bytes=len(pickle.dumps(clf)),n=len(train)))
                preds.append(np.split(clf.decision_function(vx),lengths[:-1]))
            for (c,g),values in zip(valid,zip(*preds)):
                _,mask,y=cache[c,g]
                a=np.where(mask,values,-np.inf)
                score=a.mean(axis=0)
                r=rank(score,y)
                if mode=='B_CHECK': assert r==prior[c,g]
                ledger.append(dict(case=c,mode=mode,fold=k,regime=g,rank=r,seeds=[rank(s,y) for s in a],top=int(score.argmax())))
        print(mode,[sum(x['rank']==1 for x in ledger if x['mode']==mode and x['regime']==g) for g in REGIMES],flush=True)
        result=dict(ledger=ledger,fits=fits,wall=time.monotonic()-start,cpu=time.process_time(),rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        (out/'revision.json').write_text(json.dumps(result,allow_nan=False))
    assert len(ledger)==2565 and len(fits)==135
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
