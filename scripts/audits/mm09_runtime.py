"""Timed batch-one replay, only for a trained configuration, no held-out input."""
from .mm09_model import *
from .mm09_stats import analyze

def bench(folder,out):
    candidate=analyze(folder,out)['candidate']
    j,family,key=candidate.split('_')
    assert key=='FULL'
    report,rows=verify(folder)
    assert report['gate']
    # Reuse the last walk-forward training subset. Never time in-sample examples.
    names={i:roster(pair) for i,(s,pair) in rows.items()}
    train=[(i,r) for i in rows if i<=50 for r in (STRESS if j=='2' else STRESS[:1])]
    X=[build(perturb(rows[i][1],r),names[i],False)[key] for i,r in train]
    Y=np.array([names[i].index(rows[i][0]) for i,r in train])
    prior=json.loads((out/f'round{j}.json').read_text())
    expected=[r[4] for r in prior['fits'] if r[:2]==[50,family+'_'+key]]
    models=[fit(family,X,Y,[1/(3 if j=='2' else 1)]*len(X),seed) for seed in SEEDS]
    hashes=[hashlib.sha256(pickle.dumps(m,protocol=5)).hexdigest() for m in models]
    assert expected==hashes
    dev=[i for i in rows if i>50]
    def measure(i):
        pair=rows[i][1]
        start=time.perf_counter_ns()
        services=roster(pair)
        x=build(pair,services,False)[key]
        t=time.perf_counter_ns()
        v=np.mean([predict(m,x) for m in models],axis=0)
        order=np.argsort(-v)
        stop=time.perf_counter_ns()
        assert sorted(order)==list(range(len(services)))
        y=services.index(rows[i][0])
        assert [r[3] for r in prior['ledger'] if r[:3]==[i,'clean',family+'_'+key]]==[rank(v,y)]
        return (stop-t)/1e6,(stop-start)/1e6
    for i in dev:measure(i)
    elapsed=np.array([measure(i) for _ in range(20) for i in dev])
    res=dict(candidate=candidate,indices=dev,hashes=hashes,calls=len(elapsed),
             peak_process_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             host=platform.machine(),scope='single process, warm, batch one. Excludes network, alignment and raw aggregation')
    for k,t in zip(['rank','summaries_to_order'],elapsed.T):
        res[k]=dict(ms=np.percentile(t,[50,95]).tolist(),per_second=1000/t.mean())
    (out/'runtime.json').write_text(json.dumps(res,indent=2))
    print(res)
if __name__=='__main__':bench(Path(sys.argv[1]),Path(sys.argv[2]))
