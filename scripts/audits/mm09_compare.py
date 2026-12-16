"""Identical support and phase summaries for in-process and upstream evaluations."""
import contextlib, io, json, time, sys, signal, hashlib, random, copy
from pathlib import Path
import numpy as np
import pandas as pd

STRESS=('clean','log_loss','trace_half')
def perturb(pair,regime):
    if regime=='clean':return pair
    assert regime in STRESS
    out=copy.deepcopy(pair)
    if regime=='log_loss':
        for p in out:p['l']={}
    else:
        # Fixed observable outage, independent of root label and injection order.
        svcs=set().union(*(p['t'] for p in pair))
        drop=set(sorted(svcs,key=lambda s:hashlib.sha256(('MM09:'+s).encode()).digest())[:len(svcs)//2])
        for p in out:
            p['t']={s:v for s,v in p['t'].items() if s not in drop}
            p['edges']=[e for e in p['edges'] if not drop.intersection(e[:2])]
    return out

def roster(pair):
    return sorted(set().union(*(p[k] for p in pair for k in 'mlt')))

def frames(pair):
    d=dict(logs=None,traces=None,cluster_info=None)
    for key,k,sub in [('metric','m',None),('logts','l',None),('tracets_err','t','error'),('tracets_lat','t','duration')]:
        parts=[]
        for j,p in enumerate(pair):
            cols={'time':np.arange(-60,0,5)+60*j}
            for s,v in sorted(p[k].items()):
                if k=='m':cols.update({s+'_'+a:b for a,b in sorted(v.items())})
                elif k=='l':cols[s+'_logs']=v
                else:cols[s+'_'+sub]=v[sub]
            parts.append(pd.DataFrame(cols,dtype=float))
        d[key]=pd.concat(parts,ignore_index=True)
    return d

def adapter(pair):
    d=frames(pair)
    # Both pinned functions immediately take iloc[::15]. Place only real bins
    # at those positions. No interpolation. Keep row indexes aligned across views.
    m=d['metric'].copy()
    d['metric']=m.set_axis(np.arange(0,15*len(m),15)).reindex(range(15*len(m))).reset_index(drop=True)
    pd.testing.assert_frame_equal(d['metric'].iloc[::15].reset_index(drop=True),m)
    # Reset the index after striding through data in upstream via repeated labels.
    d['metric'].index=np.repeat(np.arange(len(m)),15)
    return d

def timeout(*args):raise TimeoutError()

def run(rows,methods,output):
    records=[]
    signal.signal(signal.SIGALRM,timeout)
    for idx,(root,features) in sorted(rows.items()):
        if idx<=20:continue
        for regime in STRESS:
            pair=perturb(features,regime)
            for name,fn in methods:
                random.seed(17); np.random.seed(17)
                r=dict(index=idx,regime=regime,method=name,rank=None)
                start=time.perf_counter()
                try:
                    signal.alarm(45)
                    with contextlib.redirect_stdout(io.StringIO()):
                        if name=='EASE':
                            result=fn(frames(pair),0,dataset='torai-tt',smooth_s=3,sample_s=1)
                        else:
                            result=fn(adapter(pair),0,dataset='mm-tt' if name=='MS_BARO' else 'torai-tt',
                                      dk_select_useful=False,verbose=False)
                    order=list(dict.fromkeys(s.split('_')[0] for s in result['ranks']))
                    if not order or set(order)-set(roster(features)):raise ValueError('empty or outside')
                    r.update(rank=order.index(root)+1 if root in order else None,top=order[0],n=len(order),status='ok')
                except Exception as exc:r.update(status=type(exc).__name__,error=str(exc)[:140])
                finally:signal.alarm(0)
                r['ms']=1000*(time.perf_counter()-start)
                records.append(r)
        output.write_text(json.dumps(records,allow_nan=False))
        print(idx,[(v['method'],v['status']) for v in records[-len(methods)*3:]],flush=True)

if __name__=='__main__':
    from .mm09_verify import verify
    report,rows=verify(Path(sys.argv[1]))
    assert report['gate']
    if sys.argv[2]=='ease':
        import ease
        methods=[('EASE',ease.ease)]
    else:
        from RCAEval.e2e.torai import torai
        from RCAEval.e2e.baro import mmbaro
        methods=[('TORAI',torai),('MS_BARO',mmbaro)]
    run(rows,methods,Path(sys.argv[3]))
