"""MM-03A: fixed group-disjoint development CV; no holdout data or tuning."""
import argparse, copy, hashlib, itertools, json, time, zipfile
from pathlib import Path
import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from scipy.stats import rankdata

SHA='20d4897e4b29b2c6f4833751ed2978571beafcdd9af45d4309945bede68e73e6'
CH=('metric','logts','tracets_err','tracets_lat')
MODES=('M','CONCAT','QUALITY','CONFLICT')
REGIMES=('clean','no_logs','no_traces','permuted_logs')

def load(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==SHA
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        def read(n):return json.loads(z.read('mm02c/'+n+'.json'))
        co,fs,ls,e=map(read,('frozen_cohort','features','labels','evidence'))
    assert len(co)==len(fs)==len(ls)==len(e['rows'])==30
    assert len({r['group_hash'] for r in co})==30 and all(r['split']=='train' for r in co)
    maps=[{r['case']:r for r in x} for x in (co,fs,ls,e['rows'])]
    assert all(len(m)==30 and m.keys()==maps[0].keys() for m in maps)
    out=[]
    for i in sorted(maps[0]):
        c,f,l,b=(m[i] for m in maps);rows=f['features'];names=[r['service'] for r in rows]
        assert len(names)==len(set(names)) and names.count(l['root'])==1
        assert c['group_hash']==l['group_hash']==b['group_hash']
        for r in rows:
            assert set(r['modalities'])==set(CH)
            for x in r['modalities'].values():
                assert isinstance(x['available'],bool) and 0<=x['valid_fraction']<=1
                for k in ('z_max','z_mean','shift_max'):
                    v=x[k];assert (v is None and not x['available']) or (x['available'] and v is not None and np.isfinite(v) and v>=0)
        out.append(dict(case=i,group=c['group_hash'],system=c['dataset'],rows=rows,root=names.index(l['root']),official={m:b['methods'][m]['root_rank'] for m in ('TORAI','MS_BARO','M','MLT_equal')}))
    assert sum(len(c['rows']) for c in out)==969
    return out

def folds(cases):
    f={}
    for s in sorted({c['system'] for c in cases}):
        cs=sorted([c for c in cases if c['system']==s],key=lambda c:c['group']);assert len(cs)==10
        for j,c in enumerate(cs):f[c['case']]=j%5
    return f

def perturb(c,regime):
    rows=copy.deepcopy(c['rows'])
    if regime in ('no_logs','no_traces'):
        for r in rows:
            for k in (('logts',) if regime=='no_logs' else CH[2:]):
                r['modalities'][k]=dict(available=False,valid_fraction=0,z_max=None,z_mean=None,shift_max=None)
    elif regime=='permuted_logs':
        ix=[i for i,r in enumerate(rows) if r['modalities']['logts']['available']]
        rng=np.random.default_rng(int.from_bytes(hashlib.sha256((c['case']+'20261215').encode()).digest()[:8],'big'))
        vals=[copy.deepcopy(rows[i]['modalities']['logts']) for i in ix]
        for i,j in zip(ix,rng.permutation(len(ix))):rows[i]['modalities']['logts']=vals[j]
    elif regime!='clean':raise ValueError(regime)
    return rows

def encode(rows,mode):
    n=len(rows);basic=[];quality=[];ranks=[];masks=[]
    for ch in CH:
        xs=[r['modalities'][ch] for r in rows];mask=np.array([x['available'] for x in xs],dtype=float)
        z=np.array([x['z_max'] or 0 for x in xs]);positive=z>0;p=np.zeros(n)
        p[positive]=rankdata(z[positive],method='average')/n
        a=np.column_stack([np.log1p(z),np.log1p([x['z_mean'] or 0 for x in xs]),[x['shift_max'] or 0 for x in xs],[x['valid_fraction'] for x in xs],mask,p])
        basic.append(a);ranks.append(p);masks.append(mask)
        top=sorted(p,reverse=True);quality.extend([np.full(n,mask.mean()),np.full(n,top[0]-top[1] if n>1 else top[0])])
    if mode=='M':return basic[0]
    parts=basic[:]
    if mode in ('QUALITY','CONFLICT'):parts+=quality
    if mode=='CONFLICT':
        for i,j in itertools.combinations(range(4),2):
            both=masks[i]*masks[j];parts.extend([both*np.abs(ranks[i]-ranks[j]),both*ranks[i]*ranks[j]])
    return np.column_stack(parts)

def report(rr):
    return dict(n=len(rr),ac1=sum(r==1 for r in rr)/len(rr),ac3=sum(r<=3 for r in rr)/len(rr),mrr=float(np.mean([1/r for r in rr])))

def main(path,out):
    cs=load(path);f=folds(cs);ledger=[];start=time.perf_counter();fit_times={}
    for mode in MODES:
        fit_times[mode]=0
        for k in range(5):
            train=[c for c in cs if f[c['case']]!=k];test=[c for c in cs if f[c['case']]==k]
            assert len(train)==24 and len(test)==6 and not {c['group'] for c in train}&{c['group'] for c in test}
            x=np.vstack([encode(c['rows'],mode) for c in train]);y=np.concatenate([np.arange(len(c['rows']))==c['root'] for c in train]);w=np.concatenate([np.where(np.arange(len(c['rows']))==c['root'],.5,.5/(len(c['rows'])-1)) for c in train])
            t=time.perf_counter();sc=StandardScaler().fit(x,sample_weight=w);model=LogisticRegression(C=1,max_iter=2000,solver='lbfgs').fit(sc.transform(x),y,sample_weight=w);fit_times[mode]+=time.perf_counter()-t
            for c in test:
                for reg in REGIMES:
                    scores=model.decision_function(sc.transform(encode(perturb(c,reg),mode)));r=int(np.sum(scores>=scores[c['root']]))
                    ledger.append(dict(case=c['case'],system=c['system'],fold=k,mode=mode,regime=reg,rank=r))
    assert len(ledger)==480 and len({(r['case'],r['mode'],r['regime']) for r in ledger})==480
    results={m:{g:report([r['rank'] for r in ledger if r['mode']==m and r['regime']==g]) for g in REGIMES} for m in MODES}
    pair={}
    for g in REGIMES:
        a={r['case']:r['rank'] for r in ledger if r['mode']=='CONFLICT' and r['regime']==g};b={r['case']:r['rank'] for r in ledger if r['mode']=='QUALITY' and r['regime']==g}
        pair[g]=dict(top1_gain=sum(a[i]==1 and b[i]!=1 for i in a),top1_loss=sum(a[i]!=1 and b[i]==1 for i in a),rank_gain=sum(a[i]<b[i] for i in a),rank_loss=sum(a[i]>b[i] for i in a))
    e=dict(source_sha256=SHA,sklearn_version=sklearn.__version__,numpy_version=np.__version__,cases=30,rows=969,folds=5,fit_count=20,predictions=480,results=results,conflict_vs_quality=pair,official_clean={m:report([c['official'][m] for c in cs]) for m in ('TORAI','MS_BARO','M','MLT_equal')},fit_seconds=fit_times,wall_seconds=time.perf_counter()-start,heldout_telemetry_downloaded=0,scientific_gate='HOLD',scope='internal development CV; synthetic feature interventions, not official baseline robustness comparison; no raw text/graph encoder',ledger=ledger)
    out.write_text(json.dumps(e,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in e.items() if k!='ledger'},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();main(a.input,a.out)
