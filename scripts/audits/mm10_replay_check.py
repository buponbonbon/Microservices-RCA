"""Offline verification only. No fitting, no upstream execution, no holdout request."""
from pathlib import Path
from .mm09_verify import verify,sha
from .mm09_stats import analyze
from .mm10_lock import LOCK
from .mm10_report import report
import sys,json,zipfile

def verify_replay(folder,out):
    rep,_=verify(folder)
    assert rep==json.loads(Path('docs/research/MM09_GATE.json').read_text())
    lock=json.loads(LOCK.read_text())
    for m,h in lock['sha256'].items():
        assert sha((out/(m+'.bin')).read_bytes())==h
    for j,count in [(1,300),(2,288)]:
        d=json.loads((out/f'round{j}.json').read_text())
        assert len(d['fits'])==count
        assert len({tuple(q[:3]) for q in d['fits']})==count
        assert len({tuple(q[:3]) for q in d['ledger']})==len(d['ledger'])
    transfer=json.loads(Path('docs/research/MM09_INITIAL.json').read_text())
    for name,v in transfer.items():
        p=folder/'initial'/(name+'.zip')
        if not p.exists():p=folder/(name+'.zip')
        assert sha(p.read_bytes())==v['sha256']
        if p.parent.name=='initial':
            def read(z):
                with zipfile.ZipFile(z) as f:return json.loads(f.read(f.namelist()[0]))
            retained=read(p)
            final=read(folder/(name+'.zip'))
            assert final['episodes'][:4]==retained['episodes']
            for k,rsv in zip(['debit','requests','expanded'],final['unreported_max']):
                assert final[k]>=retained[k]+rsv
    dev=analyze(folder,out)
    original=json.loads(Path('docs/research/MM09_SCORES.json').read_text())
    # Wall time is host-dependent. Every ranking metric and comparison must match.
    for v in (dev,original):v.pop('ms')
    assert dev==original,[k for k in dev if dev[k]!=original.get(k)]
    final=report(folder,out)
    assert final==json.loads(Path('docs/research/MM10_VALIDATION.json').read_text())
    print('Verified training evidence, six partial ledgers, 15 frozen models and both decision tables.')
if __name__=='__main__':verify_replay(Path(sys.argv[1]),Path(sys.argv[2]))
