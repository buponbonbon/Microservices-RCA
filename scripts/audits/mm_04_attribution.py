"""Exact REV replay, inspect split usage and leave-block-neutral predictions. No tuning."""
from scripts.audits.mm_03d_revision import *
from collections import Counter

def main(folder,out):
    cases,records,_,_=verify(folder)
    fold=folds(cases)
    prior=json.loads((out/'revision.json').read_text())['ledger']
    lookup={(r['case'],r['regime']):r for r in prior if r['mode']=='REV'}
    cache={}
    for c,r in records.items():
        for g,run in r['runs'].items():
            f=run['features']
            x,mask=make(f,'REV')
            cache[c,g]=x,mask,list(f).index(c.split('_')[1])
    blocks=dict(metric=(0,90),log=(90,180),trace=(180,270),margin=(270,273),lag=(273,276),joint=(270,276))
    result=[]
    for k in range(5):
        train=[c for c in sorted(cases) if fold[c]!=k and (c,'clean') in cache]
        valid=[(c,g) for c in sorted(cases) if fold[c]==k for g in REGIMES]
        xs=[];ys=[];ws=[]
        for c in train:
            x,mask,y=cache[c,'clean']
            ys.append(np.arange(len(x))==y)
            xs.append(x)
            ws.append(np.where(ys[-1],.5,.5/(len(x)-1)))
        vx=np.vstack([cache[cg][0] for cg in valid])
        lengths=np.cumsum([len(cache[cg][0]) for cg in valid])
        clf=HistGradientBoostingClassifier(max_iter=60,max_depth=3,learning_rate=.08,l2_regularization=1,
                    min_samples_leaf=8,early_stopping=False,random_state=17)
        clf.fit(np.vstack(xs),np.concatenate(ys),sample_weight=np.concatenate(ws))
        splits=Counter(int(n['feature_idx']) for group in clf._predictors for tree in group for n in tree.nodes if not n['is_leaf'])
        def scores(x):
            pred=np.split(clf.decision_function(x),lengths[:-1])
            return np.array([rank(np.where(cache[cg][1],v,-np.inf),cache[cg][2]) for cg,v in zip(valid,pred)])
        orig=scores(vx)
        assert all(r==lookup[cg]['seeds'][0] for cg,r in zip(valid,orig))
        rec=dict(fold=k,n=len(valid),blocks={})
        for name,(lo,hi) in blocks.items():
            a=vx.copy();a[:,lo:hi]=0.
            alt=scores(a)
            rec['blocks'][name]=dict(splits=sum(splits[i] for i in range(lo,hi)),changed_rank=int((orig!=alt).sum()),
                lost=int(((orig==1)&(alt!=1)).sum()),gained=int(((orig!=1)&(alt==1)).sum()),
                lost_clean=int(((orig==1)&(alt!=1))[::5].sum()),lost_by_regime=((orig==1)&(alt!=1)).reshape(-1,5).sum(axis=0).tolist())
        result.append(rec)
    (out/'usage.json').write_text(json.dumps(result,indent=2)+'\n')
    for b in blocks:
        print(b,{key:np.sum([r['blocks'][b][key] for r in result],axis=0) for key in result[0]['blocks'][b]})
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
