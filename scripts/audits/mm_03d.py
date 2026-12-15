"""Small listwise rankers with masked local fusion. Training manifest only."""
import sys,json,time,resource,pickle,hashlib
from pathlib import Path
from collections import defaultdict
import numpy as np
import sklearn,scipy
from sklearn.ensemble import HistGradientBoostingClassifier
from scipy.special import softmax, logsumexp
from scipy.optimize import minimize
from scripts.audits.mm_03c_verify import verify,REGIMES

MODES='M L T CONCAT BOOST TIME STATIC QUALITY LOCAL LOCAL003 RAW DIRECTED'.split()
SEEDS=(17,29,43)

def folds(cases):
    split={}
    for s,offset in zip(['RE2-OB','RE2-SS','RE2-TT'],[0,2,3]):
        gs=sorted({r['group_hash'] for r in cases.values() if r['dataset']==s and r['history']!='pilot'})
        split.update({g:(i+offset)%5 for i,g in enumerate(gs)})
    return {k:split.get(r['group_hash'],-1) for k,r in cases.items()}

def normalize(x):
    return x/np.maximum(1e-12,x.max(axis=0))

def raw_delta(names,r,directed):
    log=np.array([r['logs'].get(n,[0]*8) for n in names])
    trace=np.array([r['traces'].get(n,[0]*5)[:4] for n in names])
    # No status fields. Compare mean log duration changes at child and parent.
    graph=np.zeros((len(names),2,3))
    for p,c,vol,child,parent,*_ in r['edges']:
        for s,side in [(p,0),(c,1)]:
            if s in names:
                graph[names.index(s),side]+=np.array([abs(vol),abs(child-parent),child-parent])
    g=graph.sum(axis=1)
    if directed: g=np.c_[g,graph[:,1]-graph[:,0]]
    extra=np.zeros((len(names),3,8+4+g.shape[1]))
    extra[:,1,:8]=log
    extra[:,2,8:]=np.c_[trace,g]
    return np.tanh(extra)

def design(f,mode,raw=None):
    names=list(f)
    v=np.array(list(f.values()))
    # Keep separate trace channels within the same expert.
    feat=np.concatenate([np.log1p(v)/5,normalize(v),v/np.maximum(1e-12,v.sum(axis=0))],axis=2)
    if mode=='TIME': feat=feat[:,:,np.concatenate([np.arange(8,15)+j*15 for j in range(3)])]
    x=np.concatenate([feat[:,:3],np.zeros_like(feat[:,:3])],axis=2)
    x[:,2,feat.shape[2]:]=feat[:,3]
    if mode in ('RAW','DIRECTED'):
        x=np.concatenate([x,raw_delta(names,raw,mode=='DIRECTED')],axis=2)
    active=v[:,:,0]>0
    active=np.c_[active[:,:2],active[:,2:].any(axis=1)]
    peak=normalize(v[:,:,2])
    e=np.c_[peak[:,:2],peak[:,2:].max(axis=1)]
    t=v[:,:,8]
    onset=np.c_[t[:,:2],t[:,2:].max(axis=1)]
    mask=active.any(axis=0)
    if mode in ('M','L','T'):
        j='MLT'.index(mode)
        return x[:,j:j+1],np.ones((len(x),1,1)),mask[j:j+1],active[:,j]
    q=np.ones_like(e)
    parts=[q]
    if mode in ('QUALITY','LOCAL','LOCAL003','RAW','DIRECTED'):
        parts+=[q*active.mean(axis=0),q*(e.max(axis=0)-e.mean(axis=0))]
    if mode in ('LOCAL','LOCAL003','RAW','DIRECTED'):
        den=np.maximum(active.sum(axis=1,keepdims=True)-1,1)
        peer=(e.sum(axis=1,keepdims=True)-e)/den
        lead=onset-(onset.sum(axis=1,keepdims=True)-onset)/den
        both=active&(active.sum(axis=1,keepdims=True)>1)
        parts+=[both*abs(e-peer),both*lead,both*e*abs(lead)]
    return x,np.stack(parts,axis=2),mask,active.any(axis=1)

def pack(rows):
    # Flatten incidents for vectorized gradients. Padded scores never enter loss.
    x,g,m,u=zip(*rows)
    lens=list(map(len,x))
    ix=np.repeat(np.arange(len(lens)),lens)
    j=np.concatenate([np.arange(n) for n in lens])
    return np.vstack(x),np.vstack(g),np.repeat(np.stack(m),lens,axis=0),ix,j,(len(lens),max(lens)),np.concatenate(u)

def predict(theta,data,gated):
    x,g,m,ix,j,shape,u=data
    p=x.shape[1]*x.shape[2]
    scores=np.einsum('ijk,jk->ij',x,theta[:p].reshape(x.shape[1:]))
    if gated:
        logits=np.einsum('ijk,jk->ij',g,theta[p:].reshape(g.shape[1:]))
        w=softmax(np.where(m,logits,-1e8),axis=1)*m
    else: w=m.astype(float)
    return (w*scores).sum(axis=1),w,scores

def loss(theta,data,roots,gated,penalty):
    x,g,m,ix,j,shape,u=data
    y,w,s=predict(theta,data,gated)
    z=np.full(shape,-1e8)
    z[ix,j]=np.where(u,y,-1e8)
    idx=np.arange(len(roots))
    val=(logsumexp(z,axis=1)-z[idx,roots]).mean()
    dz=softmax(z,axis=1)
    dz[idx,roots]-=1
    dy=dz[ix,j,None]/len(roots)
    grad=np.einsum('ij,ijk->jk',dy*w,x).ravel()
    if gated:
        b=np.einsum('ij,ijk->jk',dy*w*(s-y[:,None]),g).ravel()
        grad=np.r_[grad,b]
    return val+penalty*theta@theta/2,grad+penalty*theta

def fit(rows,roots,mode,seed):
    data=pack(rows)
    x,g,m,ix,j,shape,u=data
    gated=mode in ('STATIC','QUALITY','LOCAL','LOCAL003','RAW','DIRECTED')
    p=x[0].size+gated*g[0].size
    if mode=='BOOST':
        y=j==np.array(roots)[ix]
        weight=np.where(y,.5,.5/(np.bincount(ix)[ix]-1))
        model=HistGradientBoostingClassifier(max_iter=60,max_depth=3,learning_rate=.08,l2_regularization=1,
                    min_samples_leaf=8,early_stopping=False,random_state=seed)
        model.fit(x.reshape(len(x),-1),y,sample_weight=weight)
        return model,len(pickle.dumps(model)),60
    init=np.random.default_rng(seed).normal(0,.01,p)
    opt=minimize(loss,init,jac=True,args=(data,roots,gated,.003 if mode=='LOCAL003' else .01),method='L-BFGS-B',
                 options=dict(maxiter=300,ftol=1e-9))
    if not opt.success: raise RuntimeError(opt.message)
    return (opt.x,gated),opt.x.nbytes,int(opt.nit)

def rank(v,y):
    return int((v>=v[y]-1e-10).sum()) if y>=0 and np.isfinite(v[y]) else None

def score(model,row):
    x,g,m,u=row
    if not m.any(): return np.full(len(x),-np.inf),None
    if isinstance(model,tuple):
        s,w,_=predict(model[0],pack([row]),model[1])
        if model[1]:
            assert np.allclose(w.sum(axis=1),1) and not w[:,~m].any()
    else:
        s=model.decision_function(x.reshape(len(x),-1))
        w=None
    return np.where(u,s,-np.inf),w

def run(folder,out):
    cases,records,raw,_=verify(folder)
    f=folds(cases)
    assert sum(k>=0 for k in f.values())==57
    ledger=[];fits=[];start=time.monotonic();out.mkdir(exist_ok=True)
    for mode in MODES:
        regimes=REGIMES if mode not in ['RAW','DIRECTED'] else ['clean']
        cache={}
        for c,r in records.items():
            for reg in regimes:
                a=r['runs'].get(reg,{}).get('features')
                if not a: continue
                row=design(a,mode,raw[c] if mode in ['RAW','DIRECTED'] else None)
                root=c.split('_')[1]
                cache[c,reg]=(row,list(a).index(root) if root in a else -1)
        for fold in range(5):
            train=[c for c in sorted(cases) if f[c]!=fold and (c,'clean') in cache]
            dev=[c for c in sorted(cases) if f[c]==fold]
            assert not {cases[c]['group_hash'] for c in train}&{cases[c]['group_hash'] for c in dev}
            assert all(cases[c]['history']!='pilot' for c in dev)
            items=[cache[c,'clean'] for c in train]
            valid=[(x,y) for x,y in items if y>=0 and x[3][y]]
            inputs,roots=zip(*valid)
            models=[]
            for seed in SEEDS:
                st=time.monotonic()
                model,size,nit=fit(inputs,roots,mode,seed)
                fits.append(dict(mode=mode,fold=fold,seed=seed,n=len(valid),seconds=time.monotonic()-st,
                                 bytes=size,iterations=nit,parameters=model[0].tolist() if isinstance(model,tuple) else None))
                models.append(model)
            for c in dev:
                for reg in regimes:
                    ranks=[None]*3; k=None; variation=0.;top=None
                    if (c,reg) in cache:
                        x,y=cache[c,reg]
                        preds=[score(model,x) for model in models]
                        ranks=[rank(v,y) for v,w in preds]
                        v=np.mean([v for v,w in preds],axis=0)
                        k=rank(v,y)
                        if np.isfinite(v).any():top=int(v.argmax())
                        if preds[0][1] is not None:variation=float(np.ptp(preds[0][1],axis=0).max())
                    ledger.append(dict(case=c,fold=fold,mode=mode,regime=reg,rank=k,seeds=ranks,gate_range=variation,top=top))
        stats=[sum(r['rank']==1 for r in ledger if r['mode']==mode and r['regime']==g) for g in regimes]
        print(mode,stats,'wall',round(time.monotonic()-start,1),flush=True)
        result=dict(ledger=ledger,fits=fits,wall=time.monotonic()-start,cpu=time.process_time(),
                    rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    versions=[np.__version__,scipy.__version__,sklearn.__version__])
        (out/'rankers.json').write_text(json.dumps(result,allow_nan=False))
    assert len(ledger)==57*52 and len(fits)==180
if __name__=='__main__': run(Path(sys.argv[1]),Path(sys.argv[2]))
