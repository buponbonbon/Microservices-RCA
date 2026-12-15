"""Separate, clean-only raw evidence. Export changes and edge summaries only."""
import sys, re, json, hashlib, time
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
from scripts.audits.mm_03c import plan, pilot, REV

MARK=re.compile(r'chaos(?:blade|mesh)?|fault[ _-]?inject|inject(?:ion|ed)?|stress-ng|pumba|root[ _-]?cause|ground[ _-]?truth',re.I)
# Fixed vocabulary of generic severity terms only. Never include free tokens.
WORDS=re.compile(r'\b(error|warn(?:ing)?|exception|failed|fatal|panic|unavailable|refused|timeout|retry)\b',re.I)

def gap(a,b): return float(np.log1p(b)-np.log1p(a))

def events(df):
    df=df.copy()
    msg=df.message.fillna('').astype(str)
    flagged=msg.str.contains(MARK)
    df['kind']=msg.mask(flagged,'').str.extract(WORDS,expand=False).str.lower().fillna('other')
    out={}
    for s,g in df.groupby('container_name'):
        x=g[g.t<0]; y=g[g.t>=0]
        h=x.kind.value_counts(normalize=True); k=y.kind.value_counts(normalize=True)
        tv=float(h.subtract(k,fill_value=0).abs().sum()/2) if len(x)*len(y) else 0.
        out[s]=[1.,gap(len(x),len(y)),gap((x.kind!='other').sum(),(y.kind!='other').sum()),tv,
                *[gap(((x.t>=i-120)&(x.t<i-90)).sum(),((y.t>=i)&(y.t<i+30)).sum()) for i in range(0,120,30)]]
    return out,dict(events=len(df),markers=int(flagged.sum()),severity=int((df.kind!='other').sum()))

def spans(df,ob):
    t=df.t
    valid=(df.duration>=0)&(t+df.duration/1e6<np.where(t<0,0.,120.))
    d=df[valid].copy()
    if ob: d['serviceName']=d.serviceName.replace({'frontendservice':'frontend'})
    d['post']=d.t>=0
    d['us']=np.log1p(d.duration.astype('float64'))
    d['bad']=d.statusCode.between(400,599).astype(float)
    activity={}
    for s,g in d.groupby('serviceName'):
        x=g[~g.post]; y=g[g.post]
        change=[float(y.us.quantile(q)-x.us.quantile(q)) for q in (.5,.95)] if len(x)*len(y) else [0.,0.]
        activity[s]=[1.,gap(len(x),len(y)),*change,gap(x.bad.sum(),y.bad.sum())]
    key=['post','traceID','spanID']
    d=d.dropna(subset=key)
    d=d[(d.traceID!='')&(d.spanID!='')]
    dup=d.duplicated(key,keep=False)
    unique=d[~dup]
    src=unique[key+['serviceName','us','bad']].rename(columns={'spanID':'parentSpanID','serviceName':'caller','us':'parent_us','bad':'parent_bad'})
    edges=unique.merge(src,on=['post','traceID','parentSpanID'],validate='many_to_one')
    edges=edges[edges.caller!=edges.serviceName]
    summaries=[]
    for (p,c),g in edges.groupby(['caller','serviceName']):
        x=g[~g.post]; y=g[g.post]
        change=[float(y[k].mean()-x[k].mean()) for k in ['us','parent_us','bad','parent_bad']] if len(x)*len(y) else [0.]*4
        summaries.append([p,c,gap(len(x),len(y)),*change])
    return activity,summaries,dict(spans=len(df),excluded=int((~valid).sum()),duplicates=int(dup.sum()),
                                   cross=len(edges),codes={str(k):int(v) for k,v in d.statusCode.value_counts().items()})

def main(manifest,shard,out):
    import pyarrow.parquet as pq
    from huggingface_hub import HfApi,hf_hub_download
    from scripts.audits.mm_01b_features import times,sha,REPO
    cases=plan(manifest,shard,pilot.index())
    info=HfApi().dataset_info(REPO,revision=REV,files_metadata=True)
    assert info.sha==REV
    files={s.rfilename:s for s in info.siblings}
    errors=0
    for i,c in enumerate(cases):
        if c['system']!='TT': continue
        row=dict(case=c['case'],files={},logs={},traces={},edges=[],errors={})
        for mod,cols in [('logs',['timestamp','container_name','message']),
                         ('traces',['startTime','startTimeMillis','traceID','spanID','parentSpanID','serviceName','duration','statusCode'])]:
            if not c[mod]: continue
            try:
                path=c['case']+'/'+mod+'.parquet'
                meta=files[path]
                assert 0<meta.size<=120000000
                for attempt in range(3):
                    try:
                        p=Path(hf_hub_download(REPO,path,repo_type='dataset',revision=REV))
                        break
                    except Exception:
                        if attempt==2: raise
                        time.sleep(3**attempt)
                digest=sha(p)
                assert p.stat().st_size==meta.size
                if meta.lfs: assert digest==meta.lfs.sha256
                else: assert hashlib.sha1(('blob %d\0'%meta.size).encode()+p.read_bytes()).hexdigest()==meta.blob_id
                row['files'][mod]=[meta.size,digest]
                pf=pq.ParquetFile(p)
                assert pf.metadata.num_rows<=5000000
                parts=[]
                for batch in pf.iter_batches(columns=cols,batch_size=65536):
                    d=batch.to_pandas()
                    d['t']=times(d,mod)-c['anchor']
                    parts.append(d[(d.t>=-120)&(d.t<120)].copy())
                df=pd.concat(parts,ignore_index=True)
                assert (df.t<0).any() and (df.t>=0).any()
                if mod=='logs': row['logs'],row['log_audit']=events(df)
                else: row['traces'],row['edges'],row['trace_audit']=spans(df,c['system']=='OB')
            except Exception as exc:
                row['errors'][mod]=type(exc).__name__
                errors+=1
                import traceback
                print('failed',i,mod,type(exc).__name__,traceback.extract_tb(exc.__traceback__)[-1].lineno,flush=True)
        # Nonfinite measurements are missing, never serialize NaN as a number.
        missing=Counter()
        for source in ('logs','traces','edges'):
            vectors=row[source] if source=='edges' else row[source].values()
            for vec in vectors:
                for j,x in enumerate(vec):
                    if isinstance(x,float) and not np.isfinite(x):
                        missing[source+str(j)]+=1
                        vec[j]=None
        row['missing']=dict(missing)
        print('undefined',row['missing'],flush=True)
        with (out/'raw.jsonl').open('a') as f: print(json.dumps(row,allow_nan=False),file=f)
        print(i,c['system'],len(row['logs']),len(row['traces']),len(row['edges']),row['errors'],flush=True)
    if errors: raise RuntimeError('Raw input failures')
if __name__=='__main__': main(Path(sys.argv[1]),int(sys.argv[2]),Path(sys.argv[3]))
