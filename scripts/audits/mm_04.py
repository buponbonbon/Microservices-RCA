"""Matched grouped development statistics. Only numeric ranks and aggregates exported."""
import json,sys,hashlib
from pathlib import Path
import numpy as np
from scripts.audits.mm_03d import verify,REGIMES,folds
from collections import defaultdict,Counter

def stats(a):
    a=np.asarray(a)
    return [len(a),int((a==1).sum()),int(((a>0)&(a<=3)).sum()),round(float((1/np.where(a>0,a,np.inf)).mean()),6)]

def paired(a,b,groups,sys):
    # Cases x regimes, zeros are misses. Each repeat and condition stays with its group.
    a,b=a==1,b==1
    d=a.astype(float)-b
    by_group=np.array([d[groups==g].mean() for g in sorted(set(groups))])
    systems=np.array([sys[groups==g][0] for g in sorted(set(groups))])
    rng=np.random.default_rng(20261215)
    draws=np.column_stack([rng.choice(by_group[systems==s],size=(10000,sum(systems==s)),replace=True)
                           for s in sorted(set(systems))]).mean(axis=1)
    loo=(by_group.sum()-by_group)/(len(by_group)-1)
    return dict(gain=int((a&~b).sum()),loss=int((b&~a).sum()),delta_pp=round(float(d.mean()*100),4),
                interval_pp=np.round(100*np.quantile(draws,[.025,.975]),4).tolist(),
                positive_groups=int((by_group>0).sum()),negative_groups=int((by_group<0).sum()),
                leave_group_out_pp=np.round(100*np.array([loo.min(),loo.max()]),3).tolist())

def main(folder,out):
    cases,records,raw,audit=verify(folder)
    fold=folds(cases)
    ids=sorted([c for c in cases if fold[c]>=0])
    assert len(ids)==57
    groups=np.array([cases[c]['group_hash'] for c in ids])
    sysid=np.array([cases[c]['dataset'][-2:] for c in ids])
    faults=np.array([c.split('_')[2] for c in ids])
    history=np.array([cases[c]['history'] for c in ids])
    assert set(Counter(groups).values())=={3}
    scores={};res={};cost={};status={}
    for m in ['TORAI','MS_BARO']:
        runs=[[records[c]['runs'][g]['official'][m] for g in REGIMES] for c in ids]
        scores[m]=np.array([[x['ranks'].index(c.split('_')[1])+1 if c.split('_')[1] in x['ranks'] else 0 for x in row] for c,row in zip(ids,runs)])
        cost[m]=dict(call_seconds=sum(v['seconds'] for row in runs for v in row),
                     failures=sum(v['status']!='OK' for row in runs for v in row))
        status[m]=np.array([[x['status']=='OK' for x in row] for row in runs])
    for f in ['rankers','revision']:
        r=json.loads((out/(f+'.json')).read_text())
        res[f]={k:v for k,v in r.items() if k not in ('ledger','fits')}
        res[f]['n_fits']=len(r['fits'])
        res[f]['n_rankings']=len(r['ledger'])
        res[f]['seed_disagreements']=sum(len(set(x['seeds']))>1 for x in r['ledger'])
        for m in sorted({v['mode'] for v in r['fits']}):
            fit=[v for v in r['fits'] if v['mode']==m]
            assert len(fit)==15
            cost[m]=dict(fit_seconds=round(sum(v['seconds'] for v in fit),5),median_bytes=int(np.median([v['bytes'] for v in fit])))
            a=[v for v in r['ledger'] if v['mode']==m]
            assert all(fold[v['case']]==v['fold'] for v in a)
            lookup={(v['case'],v['regime']):v['rank'] or 0 for v in a}
            regimes=REGIMES[:1] if m in ('RAW','DIRECTED') else REGIMES
            assert len(lookup)==len(a)==len(ids)*len(regimes)
            scores[m]=np.array([[lookup[c,g] for g in regimes] for c in ids])
    assert np.array_equal(scores.pop('B_CHECK'),scores['BOOST'])
    slices={'all':np.ones(len(ids),bool),'new':history=='new','smoke':history=='smoke','natural_SS':sysid=='SS',
            'three_stream':sysid!='SS','raw_complete':np.array([bool(raw[c]['logs'] and raw[c]['traces']) for c in ids])}
    for label,arr in [('system',sysid),('fault',faults)]:
        for v in set(arr): slices[label+'_'+v]=arr==v
    result={}
    for subset,mask in sorted(slices.items()):
        result[subset]={m:{g:stats(r[mask,j]) for j,g in enumerate(REGIMES[:r.shape[1]])} for m,r in scores.items()}
    pairs={}
    for m,b in [('LOCAL','QUALITY'),('LOCAL','TORAI'),('DIRECTED','RAW'),('BOOST','TORAI'),('BOOST','B_M'),('BOOST','B_ML')]+[('REV',n) for n in ['TORAI','MS_BARO','BOOST','B_M','B_ML','B_MT','MARGIN','LAG','AUG','AUG_REV']]:
        entry={}
        for subset in ('all','new'):
            mask=slices[subset]
            for g,j in [("clean",0)]+([('stress',slice(1,None)),*[(g,j) for j,g in enumerate(REGIMES) if j]] if scores[m].shape[1]>1 else []):
                a=scores[m][mask,j];z=scores[b][mask,j]
                entry[subset+'_'+g]=paired(a,z,groups[mask],sysid[mask])
                if b in status:
                    ok=status[b][mask,j];d=(a==1).astype(float)-(z==1)
                    entry[subset+'_'+g].update(common_n=int(ok.sum()),common_pp=round(float(d[ok].mean()*100),4),
                                               failed_as_hits_pp=round(float((d-(~ok)).mean()*100),4))
        pairs[m+'-'+b]=entry
    # De-identified group sums retain matched covariance for inspection.
    compressed=[]
    for g in sorted(set(groups)):
        mask=groups==g
        compressed.append(dict(system=sysid[mask][0],family=faults[mask][0],history=history[mask][0],
                               hits={m:(v[mask]==1).sum(axis=0).tolist() for m,v in scores.items()}))
    report=dict(definition='Values [n, AC1 hits, AC3 hits, MRR]. Missing ranks get zero. Group hits ordered clean/log_loss/trace_half/delay/conflict. Context: internal CV only.',
                resources=res,cost=cost,subsets=result,pairs=pairs,group_hits=compressed)
    (out/'report.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')
    for m,a in scores.items():
        print(m,stats(a[:,0]),(a==1).sum(axis=0).tolist(),stats(a[history=='new',0]))
    for k in ('REV-TORAI','REV-MARGIN','REV-BOOST','REV-B_M','REV-B_ML','REV-AUG','DIRECTED-RAW'):
        print(k,pairs[k]['all_clean'],pairs[k].get('all_stress'))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
