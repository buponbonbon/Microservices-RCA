"""Validation only. No model changes or test loaders."""
from . import mm09r as base
from .mm09r import a6,sha,save,KEYS
from pathlib import Path
from collections import defaultdict,Counter
import zipfile,json,sys,time,os,resource

def folders(d):
    assert 61<=d['index']<=80 and d['partition']=='validation'
    return sorted({d['pre']+60*k for k in range(-3,3)} | {d['active']+60*k for k in range(-1,4)})

def plan():
    data=Path('docs/research/MM09_MANIFEST.json').read_bytes()
    assert sha(data)==base.PIN
    a=json.loads(data)
    rows=a[60:80]
    times=[t for d in rows for t in folders(d)]
    assert len(times)==len(set(times)) and min(times)>a[59]['active']+600 and max(times)<a[80]['pre']-600
    assert not set(times).intersection(t for d in a[:60] for t in base.neighborhood(d))
    return rows

def loadpin():
    assert sha(Path('pin/central.bin').read_bytes())=='50b33ab37d0409e0577636ad8b3b946a6f9fc685f564c507f7c66f0fb8405181'
    pin=json.loads(Path('pin/r-1.json').read_text())
    assert pin['metadata']==base.old.META_DIGEST and pin['manifest']==base.PIN
    return pin

def ranker():
    from .mm09_model import build,roster,predict,np
    model=Path('docs/research/MM10_FULL.json').read_bytes()
    assert sha(model)==FULL
    locked=[tuple(map(np.asarray,m)) for m in json.loads(model)]
    def apply(pair):
        start=time.perf_counter_ns()
        names=roster(pair)
        x=build(pair,names,False)['FULL']
        t=time.perf_counter_ns()
        v=np.mean([predict(m,x) for m in locked],axis=0)
        order=np.argsort(-v)
        end=time.perf_counter_ns()
        return dict(summary_ms=(end-start)/1e6,rank_ms=(end-t)/1e6,
                    order_sha=sha(json.dumps(order.tolist()).encode()))
    return apply

def main(shard):
    assert __debug__ and 0<=shard<10
    out=Path('out');out.mkdir(exist_ok=True)
    reader=base.Reader(False)
    reader.limit=22000000
    reader.plain=165000000
    reader.cache=Path('pin/central.bin').read_bytes()
    reader.base=reader.size-len(reader.cache)
    pin=loadpin();rows=plan()
    apply=ranker()
    result=dict(commit=os.environ['GITHUB_SHA'],shard=shard,episodes=[],complete=False)
    start=time.monotonic()
    def checkpoint():
        result.update(requests=reader.requests,received=reader.received,debit=reader.debit,
            expanded=reader.expanded,seconds=time.monotonic()-start,
            rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save(out/f'v{shard}.json',result)
    try:
        with zipfile.ZipFile(reader) as z:
            assert a6.prev.inventory(z)['directory_safety_pass']
            assert sha(json.dumps([(i.filename,i.CRC,i.compress_size,i.file_size,i.header_offset) for i in z.infolist()]).encode())==pin['central']
            groups=defaultdict(dict)
            for i in z.infolist():
                m=a6.SNAP.fullmatch(i.filename)
                if m:groups[int(m[1])][m[2]]=i
            assert not reader.requests
            for d in rows[2*shard:2*shard+2]:
                t=time.monotonic()
                e=base.episode(reader,z,groups,d,pin['blocked'],folders)
                e['wall_s']=time.monotonic()-t
                if e['eligible']:
                    # Time blind ordering only. No rank compared with any label on the runner.
                    try:e['timing']=apply(e['features'])
                    except Exception as exc:e['timing_error']=type(exc).__name__
                result['episodes'].append(e)
                checkpoint()
                print(d['index'],reader.requests,reader.debit,flush=True)
        result['complete']=True
    finally:checkpoint()

FULL='2f9eab3f2ed75dbbea0c557951a0d3c8d55aa94d55d7d0eb4c8cae43edae09bb'
if __name__=='__main__':main(int(sys.argv[1]))
