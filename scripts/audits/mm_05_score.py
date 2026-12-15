"""Evaluate the frozen validation exactly. Model bytes are local and hash-pinned."""
import sys, json, pickle, hashlib, subprocess, time, resource
from pathlib import Path
from collections import Counter
import numpy as np
from scripts.audits.mm_05_freeze import ARMS,SEEDS,make
from scripts.audits.mm_03c import REGIMES,source,cohort
from scripts.audits.mm_03d import rank
from scripts.audits.mm_04 import stats,paired

DIR=Path('docs/research')
PIN='6f223ddab8cef69118941b89a7f18b510a443cf64512a6b134e960b1590a3c25'
def models(folder):
    config=(DIR/'MM_05_FREEZE.json').read_bytes()
    assert hashlib.sha256(config).hexdigest()==PIN and (folder/'freeze.json').read_bytes()==config
    expected=json.loads(config)['models']
    result={}
    for name,values in expected.items():
        data=(folder/name).read_bytes()
        if [len(data),hashlib.sha256(data).hexdigest()]!=values:raise ValueError('Model hash')
        result[name]=pickle.loads(data)
    assert len(result)==21
    return result

def inputs(folder,fetch):
    with source.verified(folder/'manifest.zip',source.MANIFEST_SHA) as z:
        m=json.loads(z.read('mm01/manifest.json'))
    expected={r['case']:r for r in m['split_manifest'] if r['split']=='validation' and r['dataset'].startswith('RE2-')}
    assert len(expected)==66 and set(Counter(r['group_hash'] for r in expected.values()).values())=={3}
    assert not {x['group_hash'] for x in cohort(folder/'manifest.zip')}&{v['group_hash'] for v in expected.values()}
    receipts=json.loads((DIR/'MM_05_RECEIPTS.json').read_text())
    assert len(receipts)==11
    records={};members={};ranges=[];resources=[];source_hashes=set()
    for name,info in receipts.items():
        path=folder/name
        if fetch and not path.exists():
            with path.open('xb') as f:
                subprocess.run(['gh','api','repos/buponbonbon/Microservices-RCA/actions/artifacts/%d/zip'%info['artifact']],stdout=f,check=True)
        with source.verified(path,info['sha256']) as z:
            assert z.read('commit.txt').decode().strip()=='da26289d3febd51c67dcd77816ce2454f39f2fcf'
            assert z.read('upstream-commit.txt').decode().strip()=='eeadab4f797ed7a0012958fb86f0e4af621ddba6'
            source_hashes.add(z.read('source-hashes.txt'))
            inv=json.loads(z.read('mm03c/inventory.json'))
            rows=list(map(json.loads,z.read('mm03c/rows.jsonl').splitlines()))
            assert len(inv)==len(rows)==6
            for i,r in zip(inv,rows):
                c=r['case']
                assert c not in records and all(i[k]==v for k,v in expected[c].items())
                records[c]=r
            prov=json.loads(z.read('mm03c/members.json'))
            assert prov['bytes']<=10000000
            ranges.append([prov['bytes'],prov['requests']])
            allowed={('torai-'+i['system'],i['scenario']) for i in inv}
            for v in prov['hashes']:
                assert tuple(v['name'].split('/')[:2]) in allowed
                assert members.setdefault(v['name'],v['sha256'])==v['sha256']
            resources.append([l.strip() for l in z.read('resources.txt').decode().splitlines() if any(k in l for k in ['User time','System time','Elapsed','Maximum resident'])])
    assert records.keys()==expected.keys() and len(source_hashes)==1
    with source.verified(folder/'pilot.zip','20d4897e4b29b2c6f4833751ed2978571beafcdd9af45d4309945bede68e73e6') as z:
        assert z.read('source-hashes.txt') in source_hashes
    return expected,records,dict(unique_members=len(members),ranges=np.sum(ranges,axis=0).tolist(),shards=resources)

def decide(pairs):
    gate={}
    for g,floor in [('clean',-2),('stress',5)]:
        p=pairs['TORAI'][g]
        gate['TORAI_'+g]=min(p['delta_pp'],p['failed_as_hits_pp'])>=floor
    for m in ['MS_BARO','B_M','B_ML','B_CHECK','MARGIN','LAG']:
        p=pairs[m]['stress']
        gate['positive_'+m]=min(p['delta_pp'],p.get('failed_as_hits_pp',float('inf')))>0
    for m in ['B_CHECK','B_ML']:
        gate['stable_'+m]=pairs[m]['stress']['leave_group_out_pp'][0]>0
    return gate

def evaluate(folder,locked,out,fetch):
    model=models(locked)
    expected,records,receipt=inputs(folder,fetch)
    ids=sorted(expected)
    groups=np.array([expected[c]['group_hash'] for c in ids])
    systems=np.array([expected[c]['dataset'][-2:] for c in ids])
    faults=np.array([c.split('_')[2] for c in ids])
    assert len(set(groups))==22
    methods=['TORAI','MS_BARO']+ARMS
    pred={m:np.zeros((66,5),dtype=int) for m in methods}
    failures={m:np.zeros((66,5),dtype=bool) for m in methods}
    seconds=Counter();audit=Counter();errors=Counter();ledger=[]
    start=time.monotonic()
    for i,c in enumerate(ids):
        r=records[c]
        root=c.split('_')[1]
        s=systems[i]
        if 'input_error' in r: errors[s+' '+r['input_error']]+=1
        for j,g in enumerate(REGIMES):
            run=r['runs'].get(g,{})
            f=run.get('features')
            if f:
                assert np.isfinite(list(f.values())).all()
                assert set(f)<=set(r['runs']['clean']['features'])
                audit[s+' '+g+' inputs']+=1
                audit[s+' '+g+' root_covered']+=int(root in f)
                audit[s+' '+g+' candidates']+=len(f)
            for m in methods:
                if m in ('TORAI','MS_BARO'):
                    x=run.get('official',{}).get(m,{})
                    ranks=x.get('ranks',[])
                    seconds[m]+=x.get('seconds',0)
                    audit[m+' outside']+=x.get('outside',0)
                    if x.get('status')!='OK':
                        failures[m][i,j]=True
                        errors[m+' '+g+' '+x.get('error','no_input')]+=1
                    if root in ranks: pred[m][i,j]=ranks.index(root)+1
                elif not f:
                    failures[m][i,j]=True
                else:
                    t=time.monotonic()
                    x,mask=make(f,m)
                    scores=np.mean([model[m+'_'+str(seed)+'.pkl'].decision_function(x) for seed in SEEDS],axis=0)
                    scores=np.where(mask,scores,-np.inf)
                    y=list(f).index(root) if root in f else -1
                    pred[m][i,j]=rank(scores,y) or 0
                    seconds[m]+=time.monotonic()-t
            ledger.append([c,g,*[int(pred[m][i,j]) for m in methods]])
    assert len(ledger)==330
    table={};pairs={};slices={'all':np.ones(66,bool)}
    for tag,a in [('system',systems),('fault',faults)]:
        for key in sorted(set(a)): slices[tag+'_'+key]=a==key
    for key,mask in slices.items():
        table[key]={m:{**{g:stats(v[mask,j]) for j,g in enumerate(REGIMES)},'stress':stats(v[mask,1:].ravel())} for m,v in pred.items()}
    for m in methods:
        if m=='REV': continue
        pairs[m]={}
        for g,j in [('stress',slice(1,None)),*[(g,j) for j,g in enumerate(REGIMES)]]:
            a=pred['REV'][:,j];b=pred[m][:,j]
            p=paired(a,b,groups,systems)
            if m in ('TORAI','MS_BARO'):
                bad=failures[m][:,j]&~failures['REV'][:,j]
                common=~(failures[m][:,j]|failures['REV'][:,j])
                diff=(a==1).astype(float)-(b==1)
                p.update(common_n=int(common.sum()),common_pp=round(100*float(diff[common].mean()),4) if common.any() else None,
                         failed_as_hits_pp=round(100*float((diff-bad).mean()),4))
            pairs[m][g]=p
    gates=decide(pairs)
    result=dict(definition='RE2 validation only. Each cell [n, hits@1, hits@3, mean reciprocal rank]. Missing/failed zero credit. B_CHECK = BOOST.',
                rules=gates,test_eligible=all(gates.values()),audit=audit,errors=errors,scores=table,pairs=pairs,
                receipt=receipt,seconds=seconds,wall_scoring=time.monotonic()-start,process_cpu=time.process_time(),
                max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    out.mkdir(exist_ok=True)
    (out/'validation.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    (out/'validation_ledger.json').write_text(json.dumps([methods,ledger])+'\n')
    print(gates,errors)
    for m,v in table['all'].items(): print(m,v['clean'],v['stress'])
    print(pairs['TORAI']['clean'],pairs['TORAI']['stress'])
if __name__=='__main__': evaluate(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]),'--fetch' in sys.argv)
