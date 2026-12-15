"""Train-only shards. Export numeric service summaries, never telemetry."""
import argparse, contextlib, hashlib, io, json, re, signal, time, zipfile
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
from scripts.audits import mm_02b_official as source, mm_02c_matched as pilot

REGIMES = ('clean','log_loss','trace_half','delay','conflict')
REV = '8b6c06a7a15bcecdbf70b611a13b789c5925dc17'
CHANNELS = pilot.CHANNELS

def cohort(path):
    with source.verified(path,source.MANIFEST_SHA) as z:
        m=json.loads(z.read('mm01/manifest.json'))
    allrows=m['split_manifest']
    assert m['revision']==REV and len(set(r['case'] for r in allrows))==360
    assert Counter(r['split'] for r in allrows)==dict(train=216,validation=72,test=72)
    assert len(set((r['group_hash'],r['split']) for r in allrows))==len(set(r['group_hash'] for r in allrows))==117
    prior={r['group_hash'] for r in pilot.select(m)}
    smoke={r['group_hash'] for r in m['sample']}
    rows=[r.copy() for r in allrows if r['dataset'].startswith('RE2-') and r['split']=='train']
    groups=sorted(set(r['group_hash'] for r in rows))
    assert len(groups)==49 and set(Counter(r['group_hash'] for r in rows).values())=={3}
    for r in rows:
        g=r['group_hash']
        r.update(shard=groups.index(g)%7,history='pilot' if g in prior else 'smoke' if g in smoke else 'new')
    return rows

def plan(path,shard,idx):
    out=[]
    for r in cohort(path):
        if r['shard']!=shard: continue
        c=r['case']
        x=idx.loc[c]
        assert c==str(c) and re.fullmatch(r're2(ob|ss|tt)_[A-Za-z0-9.-]+_[a-z]+_[0-9]+',c)
        assert x.dataset==r['dataset'] and c.split('_')[1:3]==[x.root_cause_service,x.fault]
        assert source.sha(('mm-split-v1|'+x.system+'|'+x.root_cause_service+'|'+x.fault).encode())==r['group_hash']
        assert float(x.inject_time).is_integer() and 1e9<x.inject_time<2e9
        out.append(dict(r,system=x.dataset[-2:],anchor=int(x.inject_time),scenario=x.root_cause_service+'_'+x.fault,
                        logs=bool(x.has_logs),traces=bool(x.has_traces)))
    assert len(out)==21
    print('inventory',shard,Counter((r['system'],r['logs'],r['traces']) for r in out),flush=True)
    return out

class Reader(source.RangeZip):
    def read(self,n=-1):
        for attempt in range(3):
            try: return super().read(n)
            except OSError:
                if attempt==2: raise
                time.sleep(2**attempt)

def transform(d,reg,a):
    v={k:t.copy() if isinstance(t,pd.DataFrame) else t for k,t in d.items()}
    l=v['logts']
    if reg=='log_loss': v['logts']=l[['time']]
    elif reg=='trace_half':
        names=sorted({c.split('_')[0] for k in CHANNELS[2:] for c in v[k] if c!='time'})
        drop=set(np.random.default_rng(20261215).permutation(names)[:len(names)//2])
        for k in CHANNELS[2:]:
            v[k]=v[k][[c for c in v[k] if c=='time' or c.split('_')[0] not in drop]]
    elif reg=='delay':
        l['time']+=30
        v['logts']=l[l.time<a+120].reset_index(drop=True)
    elif reg=='conflict':
        names=sorted({c.split('_')[0] for c in l if c!='time'})
        order=list(np.random.default_rng(20261215).permutation(names))
        dest=dict(zip(order,order[1:]+order[:1]))
        v['logts']=l.rename(columns={c:dest[c.split('_')[0]]+'_'+c.split('_',1)[1] for c in l if c!='time'})
    elif reg!='clean': raise ValueError(reg)
    return v

def features(d,sys,a):
    # Channel vectors: available, support, peak, mean peak, shift, mass,
    # positive peak, robust peak, onset, persistence, four 30s bins, burst.
    rows={}
    for j,k in enumerate(CHANNELS):
        t=d[k]
        if t.empty: continue
        clock=t.time.to_numpy(float)-a
        assert (clock>=-120).all() and (clock<120).all() and t.columns.is_unique
        by={}
        for col in t:
            if col=='time': continue
            s=pilot.identity(col,sys,k)
            if re.search(r'inject|chaos|ground.?truth|fault.?type|root.?cause',col,re.I):
                raise ValueError('intervention marker in schema')
            rows.setdefault(s,np.zeros((4,15)))
            v=t[col].to_numpy(dtype=float)
            before=v[(clock<0)&np.isfinite(v)]
            sel=(clock>=0)&np.isfinite(v)
            b=v[sel]
            if not len(before) or not len(b): continue
            u=clock[sel]
            z=(b-before.mean())/(before.std() or 1.)
            med=np.median(before)
            scale=np.ptp(np.percentile(before,[25,75])) or 1.
            az=np.abs(z)
            bins=[max(az[(u>=i)&(u<i+30)],default=0.) for i in range(0,120,30)]
            by.setdefault(s,[]).append([az.max(),abs(np.median(b)-med)/max(abs(med),abs(np.median(b)),1e-12),
                                        max(0,z.max()),np.max(abs(b-med))/scale,
                                        1-min(u[az>=3],default=120)/120,np.mean(az>=3),*bins,
                                        np.mean(az)])
        for s,vals in by.items():
            arr=np.asarray(vals)
            peak,shift,pos,rob,onset,persist,*tail=arr.max(axis=0)
            rows[s][j]=[1,len(vals),peak,arr[:,0].mean(),shift,arr[:,0].sum(),pos,rob,onset,persist,*tail]
    if not rows: raise ValueError('empty observations')
    return {s:v.tolist() for s,v in sorted(rows.items())}

def official(d,sys,a,methods,names):
    out={}
    for name,fn in methods:
        start=time.monotonic()
        try:
            np.random.seed(0)
            signal.alarm(120)
            data={k:v.copy(deep=True) if isinstance(v,pd.DataFrame) else v for k,v in d.items()}
            with contextlib.redirect_stdout(io.StringIO()):
                r=fn(data,a,dataset=('torai-' if name=='TORAI' else 'mm-')+sys.lower(),
                     dk_select_useful=False,verbose=False)
            ranks=source.coarse(r['ranks'],sys)
            out[name]=dict(status='OK',ranks=ranks,outside=len(set(ranks)-set(names)))
        except Exception as exc:
            out[name]=dict(status='FAILED',error=type(exc).__name__,ranks=[])
        finally: signal.alarm(0)
        out[name]['seconds']=time.monotonic()-start
    return out

def main(path,shard,out):
    from RCAEval.e2e.torai import torai
    from RCAEval.e2e.baro import mmbaro
    signal.signal(signal.SIGALRM,source.timeout_handler)
    idx=pilot.index()
    cases=plan(path,shard,idx)
    source.save(out/'inventory.json',cases)
    reader=Reader()
    prov=[]
    errors=0
    with zipfile.ZipFile(reader) as z:
        assert len(set(z.namelist()))==len(z.namelist())<=4000
        for i,c in enumerate(cases):
            rec=dict(case=c['case'],runs={})
            a=c['anchor']
            try:
                data=source.load_case(z,c,prov)
                rec['clocks']={k:[len(v),float(v.time.min()-a),float(v.time.max()-a),
                                 int((v.time<a).sum()),int(v.time.duplicated().sum())]
                               for k in CHANNELS for v in [data[k]] if not v.empty}
                for reg in REGIMES:
                    d=transform(data,reg,a)
                    sub=rec['runs'][reg]={}
                    try: sub['features']=features(d,c['system'],a)
                    except Exception as e: sub['error']=type(e).__name__+' '+str(e)[:96]
                    sub['official']=official(d,c['system'],a,[('TORAI',torai),('MS_BARO',mmbaro)],sub.get('features',{}))
                    if 'error' in sub: errors+=1
            except Exception as e:
                errors+=1
                rec['input_error']=type(e).__name__+' '+str(e)[:96]
            with (out/'rows.jsonl').open('a') as f: print(json.dumps(rec,allow_nan=False,separators=(',',':')),file=f)
            source.save(out/'members.json',dict(hashes=prov,bytes=reader.received,requests=reader.requests))
            print('processed',shard,i,c['system'],len(rec['runs']),rec.get('input_error',''),errors,flush=True)
    if errors: raise RuntimeError('incomplete inputs, preserve denominators')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('manifest',type=Path)
    p.add_argument('shard',type=int,choices=range(7))
    p.add_argument('out',type=Path)
    args=p.parse_args()
    main(args.manifest,args.shard,args.out)
