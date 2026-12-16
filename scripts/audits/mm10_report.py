"""Validation decision arithmetic fixed in MM10_VALIDATION_FREEZE."""
from .mm10_score import load,REG
from .mm10_lock import METHODS
from .mm09_compare import STRESS
from .mm09_stats import score,avg
from pathlib import Path
import json,sys,zipfile
from collections import Counter,defaultdict
from scipy.stats import binomtest
import numpy as np

def contrast(a,b):
    assert len(a)==len(b)==20
    d=a-b
    w,l=int((d>0).sum()),int((d<0).sum())
    rng=np.random.default_rng(20261216)
    def ci(x):
        draw=x[rng.integers(len(x),size=(10000,len(x)))].mean(1)
        return np.percentile(draw,[2.5,97.5]).tolist()
    return dict(delta=float(d.mean()),wins=w,losses=l,incident=ci(d),block=ci(d.reshape(4,5).mean(1)),
                p_exact_unadjusted=binomtest(w,w+l).pvalue if w+l else 1.)

def decision(values,n,targets):
    candidate=METHODS[0]
    metric=['1_C_M','1_H_M']
    concat=['1_C_CONCAT','2_C_CONCAT','1_H_CONCAT']
    paired={m:{r:contrast(values[candidate,r],values[m,r]) for r in STRESS} for m in sorted(set(k[0] for k in values)) if m!=candidate}
    stress=lambda m:np.mean([values[m,r].mean() for r in STRESS[1:]])
    conditions=dict(coverage=n>=16 and targets==5,beats_all=all(paired[m]['clean']['delta']>0 for m in metric+concat),
        interaction=paired['2_C_ADD']['clean']['delta']>0,stress=bool(stress(candidate)>=max(map(stress,concat))))
    for name,group in [('metrics_bound',metric),('concat_bound',concat)]:
        best=max(values[m,'clean'].sum() for m in group)
        conditions[name]=all(paired[m]['clean']['block'][0]>0 for m in group if values[m,'clean'].sum()==best)
    return conditions,paired

def timing(led,folder):
    costs=Counter()
    zips=[]
    for name in json.loads(REG.read_text()):
        with zipfile.ZipFile(folder/(name+'.zip')) as z:
            r=json.loads(z.read(z.namelist()[0]))
        for k in ('requests','received','expanded','debit'):costs[k]+=r[k]
        zips.append(r['rss_kib'])
    rows=[e for e in led.values() if 'timing' in e]
    result=dict(transfer=costs,max_rss_kib=max(zips),n=len(rows))
    if rows:
        a=np.array([[e['timing']['rank_ms'],e['timing']['summary_ms'],e['extract_ms'],e['wall_s']*1000] for e in rows])
        for k,x in zip(['rank','summary_to_order','raw_aggregation','offline_episode','stage_sum','offline_plus_ranking'],
                       [*a.T,a[:,2]+a[:,1],a[:,3]+a[:,1]]):
            result[k]=dict(p50_p95_ms=np.percentile(x,[50,95]).tolist(),serial_per_second=1000/x.mean())
    return result

def report(folder,out):
    rows,led=load(folder)
    rr={}; times=defaultdict(list); status=defaultdict(Counter)
    methods=METHODS+['TORAI','MS_BARO','EASE']
    for filename in ['val-learned','val-ease','val-official']:
        for r in json.loads((out/(filename+'.json')).read_text()):
            key=(r['method'],r['regime'],r['index'])
            assert key not in rr and key[2] in rows
            rr[key]=r
            status[key[0]][r['status']]+=1
            if 'ms' in r:times[key[0]].append(r['ms'])
    values={};summary={}; strata=defaultdict(list); predictions=[]
    for i in range(61,81):
        if i not in rows:
            predictions.append(dict(i=i,status='unavailable'))
            continue
        root,pair=rows[i]
        pattern=''.join(str(int(root in p[k])) for p in pair for k in ('l','t'))
        strata[root].append(i);strata[pattern].append(i)
        predictions.append(dict(i=i,root=root,pattern=pattern,first=rr[METHODS[0],'clean',i]['top'],
            ranks={m:rr[m,'clean',i]['rank'] for m in methods}))
    for m in methods:
        summary[m]={}
        for regime in STRESS:
            data=np.stack([score(rr[m,regime,i]['rank'] if i in rows else None) for i in range(61,81)])
            values[m,regime]=data[:,0]
            summary[m][regime]=avg(data)
        summary[m]['eligible_clean']=avg([score(rr[m,'clean',i]['rank']) for i in rows])
    targets=Counter(root for root,pair in rows.values())
    conditions,paired=decision(values,len(rows),len(targets))
    return dict(planned=20,eligible=len(rows),targets=targets,screen=conditions,passed=all(conditions.values()),
                scores=summary,paired=paired,execution=status,system=timing(led,folder),
                upstream_ms={m:np.percentile(t,[50,95]).tolist() for m,t in times.items()},
                strata={s:dict(n=len(ii),hits={m:int(sum(values[m,'clean'][i-61] for i in ii)) for m in methods}) for s,ii in strata.items()},
                clean_ledger=predictions)
if __name__=='__main__':
    out=Path(sys.argv[2])
    result=report(Path(sys.argv[1]),out)
    (out/'validation.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    print(result['screen'],result['passed'],result['system'])
    for k,v in result['scores'].items():print(k,v['clean'],v['log_loss'][0],v['trace_half'][0])
