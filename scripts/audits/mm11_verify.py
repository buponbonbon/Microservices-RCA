"""Independent check of the public draw-level tables, no archive or model required."""
import base64
import json
import zlib
from collections import Counter
from pathlib import Path
import numpy as np

ROOT=Path('docs/research')
METHODS=['2_C_FULL','2_C_ADD','1_C_CONCAT','2_C_CONCAT','1_H_CONCAT']

def load(name):
    return json.loads((ROOT/f'MM11_{name}.json').read_text())

def unpack(item):
    shape=item['shape']
    assert shape in ([40,5,1],[40,5,256])
    buf=zlib.decompress(base64.b64decode(item['packbits_zlib_base64'],validate=True))
    bits=np.unpackbits(np.frombuffer(buf,dtype='uint8'))
    assert len(bits)==np.prod(shape)
    return bits.astype(float).reshape(shape)

def main():
    ledger=load('LEDGER')
    assert [r['index'] for r in ledger]==[i for i in range(21,61) if i!=22]
    summary=load('SUMMARY')
    draws={k:unpack(v) for k,v in load('HITS').items()}
    historical=json.loads((ROOT/'MM09_SCORES.json').read_text())['scores']
    assert all(not d[1].any() for d in draws.values())
    assert len(draws)==9
    hit={k:d.mean(axis=2) for k,d in draws.items()}
    hit['joint']=np.zeros((40,5))
    groups=Counter()
    for r in ledger:
        ix=r['index']-21
        groups[str(r['group_size'])]+=1
        assert r['exposed']==[r['mask'][2]=='1',False] and r['mask'][5]=='0'
        if r['group_size']==1:assert r['moved']==[0,0,0]
        for j,m in enumerate(METHODS):
            for k,d in draws.items():
                assert int(d[ix,j].sum())==r['hits'][k][m]
            hit['joint'][ix,j]=r['joint'][m]
            assert hit['joint'][ix,j] in (0,1/r['group_size'])
            if r['group_size']==1:assert hit['joint'][ix,j]==hit['clean'][ix,j]
    assert groups==summary['group_sizes']
    for j,m in enumerate(METHODS):
        for a,b in [('clean','clean'),('fixed','trace_half')]:
            assert np.isclose(hit[a][:,j].mean(),historical[m][b][0])
    assert np.isclose(sum(1/r['group_size'] for r in ledger)/40,summary['oracle_uniform'])
    ids=np.random.default_rng(20261216).integers(0,4,(10000,4))
    weights=np.stack([(ids==j).sum(axis=1)/4 for j in range(4)],axis=1)
    for k,data in hit.items():
        for j,m in enumerate(METHODS):
            row=summary['results'][k][m]
            np.testing.assert_allclose(row['ac1'],data[:,j].mean())
            for label,delta in [('clean_minus',hit['clean'][:,j]-data[:,j]),('full_minus',data[:,0]-data[:,j])]:
                means=np.array([x.mean() for x in np.split(delta,4)])
                np.testing.assert_allclose(row[label]['mean'],delta.mean(),atol=1e-12)
                np.testing.assert_allclose(row[label]['block95'],np.percentile(weights@means,[2.5,97.5]),atol=1e-12)
            if k in draws and draws[k].shape[-1]>1:
                ac=draws[k][:,j].mean(axis=0)
                np.testing.assert_allclose(row['draw95'],np.percentile(ac,[2.5,97.5]))
                np.testing.assert_allclose(row['mcse'],np.std(ac,ddof=1)/16)
    compare=draws['both'][:,0].sum(0)-draws['both'][:,3].sum(0)
    detail={}
    for root in sorted({r['root'] for r in ledger}):
        sub=[r for r in ledger if r['root']==root]
        detail[root]=[len(sub),sum(r['exposed'][0] for r in sub),sum(r['fixed_selected'] for r in sub)]
    print('PASS: 39 eligible, one missing, 5 models, 9 stored regimes and joint relabeling')
    print('FULL vs augmented concat, both phases, wins / ties / losses over draws',
          int((compare>0).sum()),int((compare==0).sum()),int((compare<0).sum()))
    print('Service: eligible, target visible before, target removed by fixed rule',detail)
    print('During only, initial hits lost and initial misses gained per draw',
          float((draws['clean'][:,0]*(1-draws['during'][:,0])).sum()/256),
          float(((1-draws['clean'][:,0])*draws['during'][:,0]).sum()/256))

if __name__=='__main__':main()
