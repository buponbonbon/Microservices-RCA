"""Post-decision train-only service attribution audit. No search or holdout input."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import pickle
import resource
import time

import numpy as np

from .mm09_compare import STRESS, perturb, roster
from .mm09_model import build, fit, predict, rank, ratio, SEEDS
from .mm09_verify import verify

MODELS = ('2_C_FULL', '2_C_ADD', '1_C_CONCAT', '2_C_CONCAT', '1_H_CONCAT')
ROOT = Path('docs/research')
DRAWS = 256
SEED = 20261216
LEDGERS = {
    '1': 'd67a7a74f157c1b9cc0584973b128fb9eb3aadb97abcb4c52869eb77efa24b7c',
    '2': 'f34aaac256c6996628ed6458be166a207c7ab474225b0f7f6ac2356e242862d7',
}
# Original ledgers include host timings. The independent replay regenerated
# identical scientific outcomes. Both archives are pinned, never mixed.
REPLAY = {
    '1': '95d0b8349c95bdfebdab9d99b61a64615fdb608bbb4c3731499f0c478f7ee4ae',
    '2': '5f711a82a8aaa564f0dd5eb8a106079bc2860e1d934dd224cf39911aacbc018d',
}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def input_data(folder):
    gate, rows = verify(folder)
    assert gate == json.loads((ROOT/'MM09_GATE.json').read_text())
    assert gate['gate'] and len(rows)==53 and max(rows)==60
    assert not set(rows).intersection({1,2,3,8,10,12,22})
    blobs = {j:(folder/'results'/f'round{j}.json').read_bytes() for j in LEDGERS}
    hashes = {j:digest(b) for j,b in blobs.items()}
    assert hashes in (LEDGERS,REPLAY), hashes
    expected, ranks = {}, {}
    for j,b in blobs.items():
        d = json.loads(b)
        for k,method,seed,_,h,_ in d['fits']:
            expected[k,j+'_'+method,seed] = h
        for i,r,m,q,_,_ in d['ledger']:
            ranks[i,r,j+'_'+m] = q
    names, x, y = {}, {}, {}
    for i,(root,pair) in rows.items():
        names[i] = roster(pair)
        y[i] = names[i].index(root)
        for r in STRESS:
            x[i,r] = build(perturb(pair,r),names[i],False)
    return rows,names,x,y,expected,ranks

def restore(k,rows,x,y,expected):
    models = {}
    for m in MODELS:
        rd,family,key = m.split('_')
        regimes = STRESS if rd=='2' else STRESS[:1]
        train = [(i,r) for i in rows if i<=k for r in regimes]
        assert all(i<=k for i,r in train)
        X = [x[ii][key] for ii in train]
        Y = np.asarray([y[i] for i,r in train])
        ensemble = []
        for seed in SEEDS:
            model = fit(family,X,Y,[1/len(regimes)]*len(train),seed)
            h = digest(pickle.dumps(model,protocol=5))
            if h!=expected[k,m,seed]:
                raise ValueError((k,m,seed,h,expected[k,m,seed]))
            ensemble.append(model)
        models[m] = ensemble
    return models

def scores(models,x):
    result = {}
    for m,ensemble in models.items():
        a = x[m.split('_')[-1]]
        flat = a.reshape(-1,a.shape[-1])
        values = np.mean([predict(t,flat) for t in ensemble],axis=0)
        assert np.isfinite(values).all()
        result[m] = values.reshape(a.shape[:-1])
    return result

def check(k,models,rows,x,y,ranks):
    for i in rows:
        if k<i<=k+10:
            for r in STRESS:
                for m,v in scores(models,x[i,r]).items():
                    assert rank(v,y[i])==ranks[i,r,m],(k,m,i,r)
    print('exact',k,len(models)*len(SEEDS),'reconstructed models, three regime ranks matched',flush=True)

def replay(folder):
    d = input_data(folder)
    rows,names,x,y,expected,ranks = d
    for k in range(20,60,10):
        models = restore(k,rows,x,y,expected)
        check(k,models,rows,x,y,ranks)
        yield k,models,d

def strata(obs):
    groups=defaultdict(list)
    for j,row in enumerate(obs):
        groups[tuple(row)].append(j)
    return list(groups.values())

def donors(groups,n,rng):
    dst=np.tile(np.arange(n),(DRAWS,1))
    for ids in groups:
        dst[:,ids]=np.array(ids)[rng.random((DRAWS,len(ids))).argsort(axis=1)]
    assert np.array_equal(np.sort(dst,axis=1),np.tile(np.arange(n),(DRAWS,1)))
    return dst

def combine(a,obs,g):
    """Rebuild frozen interaction terms in parallel over perturbations."""
    losses=obs[:,:,:3]*(1-obs[:,:,3:])
    shifts=-a[:,:,:,8]
    evidence=np.stack([abs(shifts[:,:,:8]).max(2),shifts[:,:,8],shifts[:,:,9]],axis=2)
    joint=obs[:,:,:3]*obs[:,:,3:]
    support=obs[:,:,3:].mean(axis=1,keepdims=True)
    quality=np.concatenate([
        losses*support,evidence*joint.mean(axis=1,keepdims=True),
        evidence[:,:,:1]*losses[:,:,1:],evidence[:,:,:1]*evidence[:,:,1:],
        evidence[:,:,1:2]*evidence[:,:,2:3],
        abs(evidence[:,:,1:2]-evidence[:,:,2:3])*joint[:,:,1:2]*joint[:,:,2:3]],axis=2)
    terms=np.concatenate([evidence,losses[:,:,1:],joint,support*losses],axis=2)
    cross=g[:,:,5:6]*terms
    base=np.concatenate([a.reshape(*obs.shape[:2],192),obs],axis=2)
    add=np.concatenate([base,g,quality],axis=2)
    return dict(CONCAT=base,ADD=add,FULL=np.concatenate([add,cross],axis=2))

def assign(x,indices):
    """Donor index maps receiver to sender. Trace-node reindexing also
    permutes graph statistics because the graph operator is equivariant."""
    m,l,t=indices
    n=m.shape[1]
    curves=x['CONCAT'][:,:192].reshape(n,12,16)
    a=np.concatenate([curves[m,:8],curves[l,8:9],curves[t,9:]],axis=2)
    obs=np.broadcast_to(x['MASK'],(*m.shape,6))
    assert all(np.array_equal(x['MASK'][p],obs) for p in indices)
    graph=x['GRAPH'][t,198:]
    return combine(a,obs,graph)

def adjacency(pair,names):
    ix={s:j for j,s in enumerate(names)}
    graph=np.zeros((2,len(ix),len(ix)))
    for j,p in enumerate(pair):
        for u,v,w in p['edges']:
            graph[j,ix[u],ix[v]]+=w
    return graph

def drop(x,adj,removed):
    """removed has draw, phase and service axes. No substitute values."""
    d,_,n=removed.shape
    obs=np.broadcast_to(x['MASK'],(d,n,6)).copy()
    curves=np.broadcast_to(x['CONCAT'][:,:192].reshape(n,12,16),(d,n,12,16)).copy()
    tr=curves[:,:,9:]
    for j,col in enumerate((2,5)):
        mask=removed[:,j]
        obs[:,:,col][mask]=0
        tr[:,:,:,j][mask]=0
        tr[:,:,:,2+3*j:5+3*j][mask]=0
        tr[:,:,:,8:][mask]=0
    edges=adj[None,:,:,:]*(~removed[:,:,:,None])*(~removed[:,:,None,:])
    g,h=edges[:,0],edges[:,1]
    og=g.sum(2,keepdims=True)-g
    oh=h.sum(2,keepdims=True)-h
    exposure=(og>0)&(oh>0)&(g>0)
    residual=np.maximum(ratio(g,h)-ratio(og,oh),0)*exposure
    w=g/np.maximum(1,g.sum(1,keepdims=True))
    graph=np.stack([np.log1p(g.sum(1)),np.log1p(g.sum(2)),ratio(g.sum(1),h.sum(1)),
                    ratio(g.sum(2),h.sum(2)),(w*exposure).sum(1),
                    (w*residual).sum(1),residual.max(1)],axis=2)
    return combine(curves,obs,graph)

def reference(pair,names,donor=None,removed=None):
    """Slow independent transformation on service dictionaries before build."""
    maps=[]
    for j in range(3):
        order=range(len(names)) if donor is None else donor[j]
        maps.append({names[k]:names[i] for i,k in enumerate(order)})
    phases=[]
    for j,p in enumerate(pair):
        deleted=set() if removed is None else {s for i,s in enumerate(names) if removed[j,i]}
        q={key:{m[s]:val for s,val in p[key].items() if key!='t' or s not in deleted}
           for key,m in zip('mlt',maps)}
        q['edges']=[[maps[2][s],maps[2][t],v] for s,t,v in p['edges']
                    if s not in deleted and t not in deleted]
        phases.append(q)
    return build(phases,names,False)

def agree(batch,slow):
    for key,v in batch.items():
        np.testing.assert_allclose(v[0],slow[key],rtol=1e-12,atol=1e-12)

def audit_episode(i,models,pair,names,y,x,stress):
    n=len(names)
    groups=strata(x['MASK'])
    peers=next(g for g in groups if y in g)
    rng=np.random.default_rng(np.random.SeedSequence([SEED,i]))
    identity=np.tile(np.arange(n),(DRAWS,1))
    perms=[donors(groups,n,rng) for _ in range(3)]
    record=dict(index=i,root=names[y],group_size=len(peers),mask=''.join(map(str,x['MASK'][y].astype(int))),
                moved=[int((a[:,y]!=y).sum()) for a in perms])
    clean=scores(models,x)
    record['joint']={m:sum(rank(v,j)==1 for j in peers)/len(peers) for m,v in clean.items()}
    # Whole-view relabeling must only relabel the score vector.
    joint=assign(x,[perms[0][:1]]*3)
    agree(joint,reference(pair,names,[perms[0][0]]*3))
    for m,v in scores(models,joint).items():
        np.testing.assert_allclose(v[0],clean[m][perms[0][0]],rtol=1e-10,atol=1e-10)
    hits=dict(clean={m:np.array([rank(v,y)==1]) for m,v in clean.items()})
    def collect(name,batch):
        hits[name]={m:(v>=v[:,y:y+1]).sum(1)==1 for m,v in scores(models,batch).items()}
    for j,key in enumerate(['metric','log','trace','independent']):
        src=[p if k==j or j==3 else identity for k,p in enumerate(perms)]
        a=assign(x,src)
        agree(a,reference(pair,names,[p[0] for p in src]))
        collect(key,a)
    tr=x['MASK'][:,[2,5]].T.astype(bool)
    avail=np.flatnonzero(tr.any(0))
    q=len(avail)//2
    chosen=avail[rng.random((DRAWS,len(avail))).argsort(axis=1)[:,:q]]
    mask=np.zeros((DRAWS,n),bool)
    mask[np.arange(DRAWS)[:,None],chosen]=True
    assert np.all(mask.sum(1)==q)
    adj=adjacency(pair,names)
    record['trace_union']=len(avail)
    record['exposed']=tr[:,y].tolist()
    record['both_selected']=int(mask[:,y].sum())
    record['fixed_selected']=bool(tr[:,y].any() and not stress['MASK'][y,[2,5]].any())
    zeros=np.zeros_like(mask)
    for name,u,v in [('both',mask,mask),('before',mask,zeros),('during',zeros,mask)]:
        flags=np.stack([u,v],axis=1)
        batch=drop(x,adj,flags)
        agree(batch,reference(pair,names,removed=flags[0]))
        collect(name,batch)
    hits['fixed']={m:np.array([rank(v,y)==1]) for m,v in scores(models,stress).items()}
    record['hits']={k:{m:int(a.sum()) for m,a in h.items()} for k,h in hits.items()}
    record['root_deleted_hits']={k:{m:int(a[mask[:,y]].sum()) for m,a in hits[k].items()}
                                 for k in ('both','before')}
    return record,hits

def aggregate(records,tensors):
    whole=np.zeros((40,len(MODELS)))
    for r in records:
        whole[r['index']-21]=[r['joint'][m] for m in MODELS]
    mean=dict(joint=whole)
    for key,v in tensors.items():
        mean[key]=v.mean(2)
    blocks=np.random.default_rng(SEED).integers(0,4,size=(10000,4))
    def estimate(a):
        b=a.reshape(4,10).mean(1)
        return dict(mean=float(a.mean()),block95=np.quantile(b[blocks].mean(1),[.025,.975]).tolist())
    results={}
    for k,v in mean.items():
        results[k]={}
        for j,m in enumerate(MODELS):
            value=dict(ac1=float(v[:,j].mean()),clean_minus=estimate(mean['clean'][:,j]-v[:,j]),
                       full_minus=estimate(v[:,0]-v[:,j]))
            if k in tensors and tensors[k].shape[-1]>1:
                draws=tensors[k][:,j,:].mean(0)
                value.update(draw95=np.quantile(draws,[.025,.975]).tolist(),
                             mcse=float(draws.std(ddof=1)/np.sqrt(DRAWS)))
            results[k][m]=value
    conditional={}
    for k in ('both','before'):
        conditional[k]={}
        for m in MODELS:
            # Equal weight per incident in each arm, restricted to pre-visible targets.
            kept=[];deleted=[]
            for r in records:
                if r['exposed'][0]:
                    count=r['both_selected']
                    wins=r['root_deleted_hits'][k][m]
                    assert 0<count<DRAWS
                    deleted.append(wins/count)
                    kept.append((r['hits'][k][m]-wins)/(DRAWS-count))
            conditional[k][m]=dict(n=len(kept),removed=float(np.mean(deleted)),retained=float(np.mean(kept)))
    sizes=Counter(r['group_size'] for r in records)
    return dict(n=len(records),planned=40,draws=DRAWS,group_sizes=dict(sorted(sizes.items())),
                oracle_uniform=sum(1/r['group_size'] for r in records)/40,
                oracle_worst_tie=sizes[1]/40,results=results,conditional=conditional)

def main(folder,out):
    start=time.monotonic()
    out.mkdir(exist_ok=True,parents=True)
    records=[]; tensors={}
    for k,models,(rows,names,x,y,expected,ranks) in replay(folder):
        for i in sorted(rows):
            if not k<i<=k+10:continue
            record,hits=audit_episode(i,models,rows[i][1],names[i],y[i],x[i,'clean'],x[i,'trace_half'])
            records.append(record)
            for key,h in hits.items():
                arr=np.stack([h[m] for m in MODELS])
                tensors.setdefault(key,np.zeros((40,*arr.shape),bool))[i-21]=arr
        print('queries',len(records),flush=True)
    assert [r['index'] for r in records]==[i for i in range(21,61) if i!=22]
    summary=aggregate(records,tensors)
    np.savez_compressed(out/'hits.npz',**tensors)
    for name,obj in [('summary',summary),('ledger',records)]:
        (out/(name+'.json')).write_text(json.dumps(obj,allow_nan=False,indent=2)+'\n')
    print('seconds',time.monotonic()-start,'peak KiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    main(args.folder,args.out)
