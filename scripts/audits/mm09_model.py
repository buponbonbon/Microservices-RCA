"""Training only. Five-second bins preserved, identifiers used only for joining."""
from .mm09_compare import *
from .mm09_verify import verify
from .mm_03c import features as legacy
from .mm_03d_revision import make as rev
from .mm_03d import SEEDS
from sklearn.ensemble import HistGradientBoostingClassifier
from scipy.optimize import minimize
from scipy.special import logsumexp,softmax
import resource, pickle, sklearn, scipy, platform

def curve(pre,post):
    # A missing phase is a censored observation, never a measured zero.
    a,b=[np.array([x for x in (v or []) if x is not None],float) for v in (pre,post)]
    x=[len(a)/12,len(b)/12]
    for v in (a,b):
        x.extend([np.arcsinh(v.mean()),np.arcsinh(v.std()),np.mean(v==0)] if len(v) else [0.]*3)
    if not len(a) or not len(b):return x+[0.]*8
    z=(b-a.mean())/(a.std() or 1.)
    rel=(b.mean()-a.mean())/(abs(a.mean())+abs(b.mean())+1e-10)
    return x+[rel,abs(rel),np.arcsinh(z.min()),np.arcsinh(z.max()),np.arcsinh(z.mean()),
              np.mean(abs(z)>=3),np.arcsinh(z[:4].mean()),np.arcsinh(z[-4:].mean())]

def ratio(x,y):
    return (x-y)/(abs(x)+abs(y)+1e-10)

def build(pair,names,with_rev=True):
    a,b=pair
    n=len(names)
    assert set(roster(pair))<=set(names)
    ms=['cpu','mem','diskio','socket','workload','latency_50','latency_90','error']
    def series(p,s):
        return [p['m'].get(s,{}).get(k) for k in ms]+[p['l'].get(s)]+[
            p['t'].get(s,{}).get(k) for k in ('count','duration','error')]
    array=np.array([[curve(u,v) for u,v in zip(series(a,s),series(b,s))] for s in names])
    obs=np.array([[s in p[k] for p in (a,b) for k in 'mlt'] for s in names],float)
    # Distinguish global reporting collapse from a local disappearing stream.
    losses=obs[:,:3]*(1-obs[:,3:])
    shifts=-array[:,:,8]
    evidence=np.stack([abs(shifts[:,:8]).max(1),shifts[:,8],shifts[:,9]],axis=1)
    joint=obs[:,:3]*obs[:,3:]
    qual=np.c_[losses*obs[:,3:].mean(0),evidence*joint.mean(0),
               evidence[:,0,None]*losses[:,1:],evidence[:,0,None]*evidence[:,1:],
               evidence[:,1]*evidence[:,2],abs(evidence[:,1]-evidence[:,2])*joint[:,1]*joint[:,2]]
    def adjacency(p):
        g=np.zeros((n,n))
        for u,v,w in p['edges']:g[names.index(u),names.index(v)]+=w
        return g
    g,h=adjacency(a),adjacency(b)
    # Define graph disappearance only for pre edges. Other outgoing calls are
    # the control for caller-wide load change. Keep support as a separate field.
    change=ratio(g,h)
    other_g=g.sum(1)[:,None]-g
    other_h=h.sum(1)[:,None]-h
    exposure=(other_g>0)*(other_h>0)*(g>0)
    residual=np.maximum(change-ratio(other_g,other_h),0)*exposure
    w=g/np.maximum(1,g.sum(0))
    excess=(w*residual).sum(0)
    graph=np.c_[np.log1p(g.sum(0)),np.log1p(g.sum(1)),ratio(g.sum(0),h.sum(0)),
                ratio(g.sum(1),h.sum(1)),(w*exposure).sum(0),excess,residual.max(0)]
    cross=excess[:,None]*np.c_[evidence,losses[:,1:],joint,obs[:,3:].mean(0)*losses]
    m,l,t=[v.reshape(n,-1) for v in (array[:,:8],array[:,8],array[:,9:])]
    base=np.c_[m,l,t,obs]
    x=dict(M=m,L=l,T=np.c_[t,graph],ML=np.c_[m,l],MT=np.c_[m,t,graph],
           CONCAT=base,QUALITY=np.c_[base,qual],GRAPH=np.c_[base,graph],
           ADD=np.c_[base,graph,qual],FULL=np.c_[base,graph,qual,cross],
           MASK=obs,PRE=array[:,:,[0,2,3,4]].reshape(n,-1))
    if with_rev:
        f=legacy(frames(pair),'TT',0)
        f={s:f.get(s,np.zeros((4,15)).tolist()) for s in names}
        x['REV']=rev(f,'REV')[0]
    assert all(np.isfinite(v).all() for v in x.values())
    return x

def rank(v,y):
    return int(np.sum(v>=v[y]))

def fit(family,X,Y,weights,seed):
    if family=='H':
        clf=HistGradientBoostingClassifier(max_iter=60,max_depth=3,learning_rate=.08,
            l2_regularization=1,min_samples_leaf=8,early_stopping=False,random_state=seed)
        labels=[np.arange(len(x))==y for x,y in zip(X,Y)]
        w=[s*np.where(z,.5,.5/(len(z)-1)) for z,s in zip(labels,weights)]
        return clf.fit(np.vstack(X),np.concatenate(labels),sample_weight=np.concatenate(w))
    raw=np.vstack(X)
    mu=raw.mean(0)
    sd=raw.std(0)
    sd[sd<1e-8]=1
    z=(raw-mu)/sd
    start=np.r_[0,np.cumsum(list(map(len,X)))[:-1]]
    g=np.repeat(np.arange(len(X)),list(map(len,X)))
    w=np.asarray(weights)/sum(weights)
    def fun(theta):
        v=z@theta
        top=np.maximum.reduceat(v,start)
        exp=np.exp(v-top[g])
        den=np.add.reduceat(exp,start)
        p=exp/den[g]
        p[start+Y]-=1
        return (w@(np.log(den)+top-v[start+Y])+.015*(theta@theta),z.T@(p*w[g])+.03*theta)
    res=minimize(fun,np.random.default_rng(seed).normal(0,1e-4,z.shape[1]),jac=True,method='L-BFGS-B',
                 options={'maxiter':500,'ftol':1e-11,'gtol':1e-7})
    assert res.success,res.message
    return mu,sd,res.x

def predict(model,x):
    if isinstance(model,tuple):
        m,s,w=model
        return ((x-m)/s)@w
    return model.decision_function(x)

def run(folder,out,round_id):
    assert round_id in (1,2)
    report,rows=verify(folder)
    assert report['gate']
    out.mkdir(exist_ok=True)
    start=time.monotonic()
    data={}; y={}; ledger=[]; fits=[]; names={}; flags={}
    for i,(root,pair) in sorted(rows.items()):
        names[i]=roster(pair); y[i]=names[i].index(root)
        flags[i]=''.join(str(int(root in p[k])) for p in pair for k in 'lt')
        for r in STRESS:
            x=build(perturb(pair,r),names[i],round_id==1)
            data[i,r]=x
            if i>20 and round_id==1:
                scores=[]
                for key in ('M','L','T'):
                    q=x[key][:,:{'M':128,'L':16,'T':48}[key]].reshape(len(names[i]),-1,16)
                    u=np.abs(q[:,:,10:12]).max(axis=(1,2))
                    scores.append(u/max(u.max(),1e-10))
                    ledger.append([i,r,'Z_'+key,rank(u,y[i]),int(u.argmax()),[]])
                u=np.mean(scores,axis=0)
                ledger.append([i,r,'Z_equal',rank(u,y[i]),int(u.argmax()),[]])
    for k in (20,30,40,50):
        train=[(i,r) for i in rows if i<=k for r in (STRESS if round_id==2 else STRESS[:1])]
        dev=[(i,r) for i in rows if k<i<=k+10 for r in STRESS]
        if not dev:continue
        for family in ('H','C'):
            for key in data[train[0]]:
                if key=='REV' and family=='C':continue
                ident=family+'_'+key
                xx=[data[j][key] for j in train]
                yy=np.array([y[i] for i,r in train])
                vx=[data[j][key] for j in dev]
                boundaries=np.cumsum(list(map(len,vx)))[:-1]
                pred=[]
                for seed in SEEDS:
                    t=time.perf_counter()
                    model=fit(family,xx,yy,[1/(3 if round_id==2 else 1)]*len(xx),seed)
                    elapsed=time.perf_counter()-t
                    blob=pickle.dumps(model,protocol=5)
                    fits.append([k,ident,seed,len(blob),hashlib.sha256(blob).hexdigest(),elapsed])
                    p=predict(model,np.vstack(vx))
                    assert np.isfinite(p).all() and np.array_equal(p,predict(pickle.loads(blob),np.vstack(vx)))
                    pred.append(np.split(p,boundaries))
                for (i,r),values in zip(dev,zip(*pred)):
                    v=np.mean(values,0)
                    ledger.append([i,r,ident,rank(v,y[i]),int(v.argmax()),[rank(q,y[i]) for q in values]])
        result=dict(ledger=ledger,fits=fits,flags=flags,names=names,targets=y,seconds=time.monotonic()-start,
            rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,versions=[platform.python_version(),np.__version__,sklearn.__version__,scipy.__version__,pd.__version__])
        (out/f'round{round_id}.json').write_text(json.dumps(result,allow_nan=False))
        print(k,len(fits),len(ledger),result['seconds'],flush=True)

if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
