"""Fit once using strict RE2 training only. Keep model bytes private."""
import pickle,hashlib,json,sys,platform
from pathlib import Path
import sklearn,numpy as np
from scripts.audits.mm_03d_revision import make,SEEDS,HistGradientBoostingClassifier,verify

ARMS=['REV','B_M','B_ML','B_MT','B_CHECK','MARGIN','LAG']

def freeze(folder,out):
    cases,rows,_,_=verify(folder)
    train=sorted(c for c in rows if rows[c]['runs'])
    assert len(train)==146 and all(cases[c]['split']=='train' for c in train)
    out.mkdir(exist_ok=True)
    record={'python':platform.python_version(),'numpy':np.__version__,'sklearn':sklearn.__version__,
            'train_sha256':hashlib.sha256(json.dumps(train).encode()).hexdigest(),'models':{}}
    for mode in ARMS:
        x=[];ys=[];ws=[]
        for c in train:
            f=rows[c]['runs']['clean']['features']
            a,mask=make(f,mode)
            y=np.arange(len(f))==list(f).index(c.split('_')[1])
            assert mask[y].all()
            x.append(a);ys.append(y);ws.append(np.where(y,.5,.5/(len(a)-1)))
        for seed in SEEDS:
            model=HistGradientBoostingClassifier(max_iter=60,max_depth=3,learning_rate=.08,l2_regularization=1,
                        min_samples_leaf=8,early_stopping=False,random_state=seed)
            model.fit(np.vstack(x),np.concatenate(ys),sample_weight=np.concatenate(ws))
            data=pickle.dumps(model,protocol=5)
            name=mode+'_'+str(seed)+'.pkl'
            record['models'][name]=[len(data),hashlib.sha256(data).hexdigest()]
            (out/name).write_bytes(data)
    (out/'freeze.json').write_text(json.dumps(record,indent=2)+'\n')
if __name__=='__main__':freeze(Path(sys.argv[1]),Path(sys.argv[2]))
