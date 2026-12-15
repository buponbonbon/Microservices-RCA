"""MM-03B: train-only listwise adaptive modality weighting, fixed 3 seeds."""
import argparse, json, time, hashlib
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax, logsumexp
from scipy.stats import rankdata
try:
    from scripts.audits.mm_03a_ranker import load, folds, perturb, report, REGIMES
except ModuleNotFoundError:
    from mm03a_ranker import load, folds, perturb, report, REGIMES
MODES=('STATIC','QUALITY_GATE','CONFLICT_GATE')
SEEDS=(17,29,43)
TEMP=8.; REG=.05
CHANNELS=('metric','logts','tracets_err','tracets_lat')

def inputs(rows):
    scores=[]; masks=[]
    for ch in CHANNELS:
        x=[r['modalities'][ch] for r in rows]
        mask=np.array([v['available'] for v in x],bool)
        z=np.log1p([v['z_max'] or 0. for v in x]); p=np.zeros(len(z)); pos=z>0
        p[pos]=rankdata(z[pos],method='average')/pos.sum()
        scores.append(.5*p+.5*z/max(z.max(),1e-12)); masks.append(mask)
    s=np.array(scores); m=np.array(masks)
    # Trace error and latency are channels of one modality, not two votes.
    count=m[2:].sum(axis=0); trace=(s[2:]*m[2:]).sum(axis=0)/np.maximum(count,1)
    E=np.stack([s[0],s[1],trace],axis=1); M=np.stack([m[0],m[1],count>0],axis=1)
    present=M.any(axis=0); q=[]; distributions=[]
    for j in range(3):
        v=E[:,j]; ordered=np.sort(v); prob=v/v.sum() if v.sum()>0 else np.zeros(len(v))
        distributions.append(prob)
        q.append([M[:,j].mean(),ordered[-1]-ordered[-2],v.max()-v.mean()])
    q=np.array(q); d=[]
    for j in range(3):
        # Mean total variation from other present, nonzero evidence distributions.
        others=[.5*np.abs(distributions[j]-distributions[k]).sum() for k in range(3) if k!=j and present[k] and E[:,k].sum()>0]
        d.append([np.mean(others) if others and E[:,j].sum()>0 else 0.,len(others)/2.])
    return E,present,q,np.array(d)

def design(inp,mode):
    E,present,q,d=inp
    x=np.ones((3,1))
    if mode!='STATIC':x=np.column_stack([x,q])
    if mode=='CONFLICT_GATE':x=np.column_stack([x,d])
    return x

def predict(theta,inp,mode):
    E,present,_,_=inp; X=design(inp,mode); B=theta.reshape(X.shape)
    logits=(B*X).sum(axis=1); w=np.zeros(3);w[present]=softmax(logits[present])
    return E@w,w,X

def loss(theta,items,mode):
    total=0.; grad=np.zeros_like(theta)
    for inp,root in items:
        E=inp[0]; scores,w,X=predict(theta,inp,mode); a=TEMP*scores
        total+=logsumexp(a)-a[root]; p=softmax(a);p[root]-=1
        g=TEMP*(p@E); dl=w*(g-w@g);grad+=(dl[:,None]*X).ravel()
    return total/len(items)+REG*np.dot(theta,theta)/2,grad/len(items)+REG*theta

def run(path,out):
    start=time.perf_counter();cs=load(path);f=folds(cs)
    cache={(c['case'],r):inputs(perturb(c,r)) for c in cs for r in REGIMES}
    assert all(v[1].any() for v in cache.values())
    ledger=[];fit=[];contracts=[]
    for mode in MODES:
        for seed in SEEDS:
            for k in range(5):
                train=[c for c in cs if f[c['case']]!=k];test=[c for c in cs if f[c['case']]==k]
                assert len(train)==24 and len(test)==6 and not {c['group'] for c in train}&{c['group'] for c in test}
                items=[(cache[(c['case'],'clean')],c['root']) for c in train]
                n=design(items[0][0],mode).size;init=np.random.default_rng(seed).normal(0,.01,n)
                t=time.perf_counter(); opt=minimize(loss,init,args=(items,mode),jac=True,method='L-BFGS-B',options={'maxiter':300,'ftol':1e-10,'gtol':1e-7});elapsed=time.perf_counter()-t
                if not opt.success:raise RuntimeError(str(opt.message))
                fit.append(dict(mode=mode,seed=seed,fold=k,seconds=elapsed,iterations=int(opt.nit),objective=float(opt.fun),parameters=opt.x.tolist()))
                for c in test:
                    for r in REGIMES:
                        inp=cache[(c['case'],r)];s,w,_=predict(opt.x,inp,mode)
                        assert np.isclose(w.sum(),1) and np.all(w[~inp[1]]==0) and np.isfinite(s).all()
                        ledger.append(dict(case=c['case'],system=c['system'],fold=k,seed=seed,mode=mode,regime=r,rank=int(np.sum(s>=s[c['root']])),weights=w.tolist()))
    assert len(ledger)==1080 and len({(x['case'],x['seed'],x['mode'],x['regime']) for x in ledger})==1080
    results={m:{str(seed):{r:report([x['rank'] for x in ledger if x['mode']==m and x['seed']==seed and x['regime']==r]) for r in REGIMES} for seed in SEEDS} for m in MODES}
    systems={m:{s:report([x['rank'] for x in ledger if x['mode']==m and x['seed']==17 and x['regime']=='clean' and x['system']==s]) for s in sorted({c['system'] for c in cs})} for m in MODES}
    paired={}
    for mode in MODES:
        paired[mode]={}
        for r in REGIMES:
            a={x['case']:x['rank'] for x in ledger if x['mode']==mode and x['seed']==17 and x['regime']==r}
            b={x['case']:x['rank'] for x in ledger if x['mode']=='QUALITY_GATE' and x['seed']==17 and x['regime']==r}
            paired[mode][r]={'gain':sum(a[i]==1 and b[i]!=1 for i in a),'loss':sum(a[i]!=1 and b[i]==1 for i in a)}
        a={x['case']:x['rank'] for x in ledger if x['mode']==mode and x['seed']==17 and x['regime']=='clean'};b={c['case']:c['official']['TORAI'] for c in cs}
        paired[mode]['vs_torai_clean']={'gain':sum(a[i]==1 and b[i]!=1 for i in a),'loss':sum(a[i]!=1 and b[i]==1 for i in a)}
    # Within same fold, measure actual variation on the same all-three-present subset.
    variation={}
    for m in MODES:
        vals=[]
        for k in range(5):
            w=np.array([x['weights'] for x in ledger if x['mode']==m and x['seed']==17 and x['regime']=='clean' and x['fold']==k and all(cache[(x['case'],'clean')][1])])
            if len(w)>1:vals.append(float(np.ptp(w,axis=0).max()))
        variation[m]=max(vals,default=0.)
    e=dict(scope='second exploratory round; same 30 development groups; processed channels; no held-out telemetry; synthetic feature interventions only',source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),seeds=list(SEEDS),cases=30,fit_count=len(fit),predictions=len(ledger),results=results,systems_seed17=systems,paired_seed17=paired,weight_variation_same_fold_present=variation,fit=fit,ledger=ledger,wall_seconds=time.perf_counter()-start)
    out.write_text(json.dumps(e,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in e.items() if k not in ('fit','ledger')},indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();run(a.input,a.out)
