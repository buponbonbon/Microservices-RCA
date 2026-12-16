"""Frozen validation eligibility and scoring. No test route."""
from .mm10_validation import plan,folders,KEYS,base,sha
from .mm09_verify import verify,digest
from .mm09_compare import run,STRESS,roster,perturb
import json,sys,zipfile,hashlib
from pathlib import Path
from collections import Counter
import numpy as np

REG=Path('docs/research/MM10_RECEIPTS.json')
def load(folder):
    rep,train=verify(folder)
    assert rep['gate'] and rep['digest']==json.loads(Path('docs/research/MM10_LOCK.json').read_text())['training']
    val=plan()
    receipt=json.loads(REG.read_text())
    seen={}; rows={}; ledger={}
    def claim(v,i):
        assert seen.setdefault(v,i)==i
    for j in range(-1,22):
        name=('pin' if j==-1 else 'shard-'+str(j) if j<12 else 'val-'+str(j-12))
        path=folder/(name+'.zip')
        if j>=12:assert sha(path.read_bytes())==receipt[name]['sha256']
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None and len(z.namelist())==1
            r=json.loads(z.read(z.namelist()[0]))
        if j==-1:
            pin=r
            continue
        if j>=12:
            assert r['commit']==receipt[name]['commit'] and r['shard']==j-12
            assert r['received']<=r['debit']<=22000000 and r['expanded']<=165000000 and r['requests']<=550
            assert len(r['episodes'])<=2
        for k,e in enumerate(r['episodes']):
            i=e['index']
            d=pin['train'][i-1] if j<12 else val[i-61]
            if j>=12:
                assert i==61+2*(j-12)+k==d['index']
                assert Counter((x['folder'],x['key']) for x in e['items'])==Counter((t,m) for t in folders(d) for m in KEYS)
                assert base.choose(e['items'],d,pin['blocked'])[0]==e['selected']
                ledger[i]=e
            for v in e['items']:
                claim(('folder',v['folder']),i)
                if 'sha256' in v:
                    assert v['crc_verified'] and v['bytes']<=5000000
                    claim(('payload',v['sha256']),i)
            if not e['eligible']:continue
            members={x['path']:x for x in e['items'] if 'path' in x}
            for phase,pp in zip(e['features'],e['selected']):
                times=set()
                for p in pp:
                    info=members[p]
                    assert info['pass_clock']
                    times.add(info['minute'])
                assert len(times)==1 and d['root'] in roster([phase])
                claim(('minute',times.pop()),i)
                claim(('feature',digest(phase)),i)
            if j>=12:rows[i]=(d['root'],e['features'])
    return rows,ledger

def score(folder,out):
    from .mm09_model import build,predict,rank,pickle
    from .mm10_lock import LOCK,METHODS
    rows,led=load(folder)
    locked=json.loads(LOCK.read_text())
    scores=[]; models={}
    for name in METHODS:
        blob=(out/(name+'.bin')).read_bytes()
        assert sha(blob)==locked['sha256'][name]
        models[name]=pickle.loads(blob)
    for i,(root,pair) in rows.items():
        names=roster(pair);y=names.index(root)
        for regime in STRESS:
            x=build(perturb(pair,regime),names)
            for name,ensemble in models.items():
                key=name.split('_')[-1]
                v=np.mean([predict(m,x[key]) for m in ensemble],axis=0)
                assert np.isfinite(v).all()
                if name==locked['candidate'] and regime=='clean' and 'timing' in led[i]:
                    assert led[i]['timing']['order_sha']==sha(json.dumps(np.argsort(-v).tolist()).encode())
                scores.append(dict(index=i,regime=regime,method=name,rank=rank(v,y),top=names[int(v.argmax())],
                                   status='ok',n=len(v)))
    (out/'val-learned.json').write_text(json.dumps(scores))
if __name__=='__main__':
    folder,out=Path(sys.argv[1]),Path(sys.argv[2])
    if sys.argv[3]=='local':score(folder,out)
    else:
        rows,_=load(folder)
        if sys.argv[3]=='ease':
            import ease
            methods=[('EASE',ease.ease)]
        else:
            from RCAEval.e2e.torai import torai
            from RCAEval.e2e.baro import mmbaro
            methods=[('TORAI',torai),('MS_BARO',mmbaro)]
        run(rows,methods,out/('val-'+sys.argv[3]+'.json'))
