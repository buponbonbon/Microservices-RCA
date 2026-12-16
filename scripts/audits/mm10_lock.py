"""One full training refit after completing both development rounds. No validation access."""
from .mm09_model import *
from .mm09r import sha
import os
LOCK=Path('docs/research/MM10_LOCK.json')
METHODS='2_C_FULL 1_C_M 1_H_M 1_C_CONCAT 2_C_CONCAT 1_H_CONCAT 1_H_REV 2_C_ADD 2_C_GRAPH 2_C_T 1_C_MASK 1_C_PRE 2_C_QUALITY 2_C_MT 2_C_ML'.split()

def lock(folder,out):
    report,rows=verify(folder)
    assert report['gate'] and len(rows)==53
    X={};y={}
    for i,(root,pair) in rows.items():
        names=roster(pair)
        y[i]=names.index(root)
        for r in STRESS:X[i,r]=build(perturb(pair,r),names,r=='clean')
    checks={}
    for method in METHODS:
        rd,family,key=method.split('_')
        regimes=STRESS if rd=='2' else STRESS[:1]
        train=[(i,r) for i in rows for r in regimes]
        xx=[X[k][key] for k in train]
        yy=np.array([y[i] for i,r in train])
        models=[fit(family,xx,yy,[1/len(regimes)]*len(yy),seed) for seed in SEEDS]
        # Local, trusted model bytes only. Replay refits verify hashes before use.
        blob=pickle.dumps(models,protocol=5)
        (out/(method+'.bin')).write_bytes(blob)
        checks[method]=sha(blob)
    return dict(training=report['digest'],candidate=METHODS[0],seeds=SEEDS,sha256=checks,
                versions=[platform.python_version(),np.__version__,sklearn.__version__,scipy.__version__,pd.__version__])
if __name__=='__main__':
    raw=json.dumps(lock(Path(sys.argv[1]),Path(sys.argv[2])),indent=2)+'\n'
    if LOCK.exists():assert LOCK.read_text()==raw
    else:LOCK.write_text(raw)
    print(sha(raw.encode()))
