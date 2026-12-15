"""Independent ledger recount, no fitting. Exact sign-flip is descriptive only."""
import json,sys,itertools,zipfile
from collections import Counter
from pathlib import Path

def recount(folder,out):
    methods,rows=json.loads((out/'validation_ledger.json').read_text())
    report=json.loads((out/'validation.json').read_text())
    with zipfile.ZipFile(folder/'manifest.zip') as z:
        manifest=json.loads(z.read('mm01/manifest.json'))['split_manifest']
    groups={r['case']:r['group_hash'] for r in manifest if r['split']=='validation' and r['dataset'].startswith('RE2-')}
    originals={}
    for i in range(11):
        with zipfile.ZipFile(folder/('val%d.zip'%i)) as z:
            for row in map(json.loads,z.read('mm03c/rows.jsonl').splitlines()):
                originals[row['case']]=row
    assert set(originals)==set(groups) and len(rows)==len(set(tuple(r[:2]) for r in rows))==330
    for r in rows:
        c,g=r[:2]
        for m in ['TORAI','MS_BARO']:
            ranks=originals[c]['runs'].get(g,{}).get('official',{}).get(m,{}).get('ranks',[])
            assert r[2+methods.index(m)]==next((i+1 for i,n in enumerate(ranks) if n==c.split('_')[1]),0)
    for key in ['clean','stress','log_loss','delay','trace_half','conflict']:
        subset=[r for r in rows if r[1]==key or (key=='stress' and r[1]!='clean')]
        for j,m in enumerate(methods):
            a=[r[j+2] for r in subset]
            assert [len(a),a.count(1),sum(a.count(i) for i in (1,2,3)),round(sum(1/i for i in a if i)/len(a),6)]==report['scores']['all'][m][key]
            if m=='REV':continue
            count=Counter()
            for r in subset:
                count[groups[r[0]]]+=int(r[methods.index('REV')+2]==1)-int(r[2+j]==1)
            assert len(count)==22 and round(sum(count.values())/len(a)*100,4)==report['pairs'][m][key]['delta_pp']
            if key=='stress':
                d=[x for x in count.values() if x]
                p=sum(abs(sum(x*y for x,y in zip(d,s)))>=abs(sum(d)) for s in itertools.product([-1,1],repeat=len(d)))/2**len(d)
                print('exploratory sign flip',m,len(d),p)
    print('verified',len(groups),len(methods),len(rows))
if __name__=='__main__':recount(Path(sys.argv[1]),Path(sys.argv[2]))
