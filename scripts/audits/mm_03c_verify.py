"""Rebuild verified training records from Actions ZIPs. Run from repo root."""
import json,zipfile,hashlib,sys,subprocess
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
from scripts.audits.mm_03c import cohort,REGIMES,source

REGISTRY=Path('docs/research/MM_03C_RECEIPTS.json')
def verify(folder,fetch=False):
    receipts=json.loads(REGISTRY.read_text())
    cases={};raw={};processed={};prior={};members={};budget=[];source_hashes=set()
    for name,ref in receipts.items():
        path=folder/name
        if fetch and not path.exists():
            with path.open('xb') as f:
                subprocess.run(['gh','api','repos/buponbonbon/Microservices-RCA/actions/artifacts/%d/zip'%ref['artifact']],stdout=f,check=True)
        with source.verified(path,ref['sha256']) as z:
            assert z.read('commit.txt').decode().strip()==ref['commit']
            if name=='manifest.zip':
                cases={r['case']:r for r in cohort(path)}
            elif name=='pilot.zip':
                prior={f['name']:f['sha256'] for f in json.loads(z.read('mm02c/selected_members.json'))}
            elif name.startswith(('proc','clock')):
                assert z.read('upstream-commit.txt').decode().strip()=='eeadab4f797ed7a0012958fb86f0e4af621ddba6'
                source_hashes.add(z.read('source-hashes.txt'))
                m=json.loads(z.read('mm03c/members.json'))
                assert 0<m['bytes']<=20000000
                budget.append([m['bytes'],m['requests']])
                for f in m['hashes']:
                    assert members.setdefault(f['name'],f['sha256'])==f['sha256']
                inv=json.loads(z.read('mm03c/inventory.json'))
                rows=list(map(json.loads,z.read('mm03c/rows.jsonl').splitlines()))
                assert len(rows)==len(inv)==(1 if name.startswith('clock') else 21)
                for r,i in zip(rows,inv):
                    assert r['case']==i['case']
                    if name.startswith('clock'):
                        old=processed[i['case']]
                        assert old['meta']==i and old.get('input_error')=='ValueError Invalid time'
                        if not r['runs']: continue
                    else: assert i['case'] not in processed
                    processed[r['case']]=dict(r,meta=i)
            else:
                for line in z.read('mmraw/raw.jsonl').splitlines():
                    r=json.loads(line)
                    assert r['case'] not in raw
                    raw[r['case']]=r
    assert len(source_hashes)==1 and len(budget) in (7,8) and set(raw)==set(cases)==set(processed)
    assert prior and all(members.get(n)==v for n,v in prior.items())
    coverage=defaultdict(Counter);calls=Counter();clocks=Counter();issues=[];raw_issues=[]
    allowed=set()
    for c,i in cases.items():
        r=processed[c]
        s=i['dataset'][-2:]; t=coverage[s]
        assert all(r['meta'][k]==v for k,v in i.items())
        allowed.add(('torai-'+s,r['meta']['scenario']))
        t['n']+=1
        for k in ['logs','traces']:
            t[k+'_indexed']+=int(r['meta'][k])
            t[k+'_raw_supported']+=int(bool(raw[c][k]))
        if raw[c]['errors']: raw_issues.append([c,raw[c]['errors']])
        for k in ['log_audit','trace_audit','missing']:
            t.update({j:v for j,v in raw[c].get(k,{}).items() if j!='codes'})
        t['raw_files']+=len(raw[c]['files'])
        t['raw_bytes']+=sum(x[0] for x in raw[c]['files'].values())
        root=c.split('_')[1]
        for k,(n,lo,hi,pre,dups) in r.get('clocks',{}).items():
            assert -120<=lo<0<=hi<120 and 0<pre<n
            clocks[str((s,k,n,pre,dups))]+=1
        for g in REGIMES:
            run=r['runs'].get(g,{})
            f=run.get('features',{})
            if not f: issues.append([c,g,r.get('input_error',run.get('error'))])
            if g=='clean' and f:
                t['candidate_rows']+=len(f)
                t['root_covered']+=int(root in f)
                t['raw_outside']+=len((set(raw[c]['logs'])|set(raw[c]['traces']))-set(f))
                t['ambiguous_prefix_pairs']+=sum(x!=y and x.startswith(y) for x in f for y in f)
                a=np.array(list(f.values()))[:,:,0]>0
                t['three_source_rows']+=int((a[:,0]&a[:,1]&a[:,2:].any(axis=1)).sum())
                for m,mask in zip(['M','L','T'],[a[:,0],a[:,1],a[:,2:].any(axis=1)]):
                    t['any_'+m]+=int(mask.any())
            if f:
                assert set(f)<=set(r['runs']['clean']['features'])
                assert np.isfinite(np.array(list(f.values()))).all()
            for method in ['TORAI','MS_BARO']:
                o=run.get('official',{}).get(method,{})
                calls[method+'_'+o.get('status','no_input')]+=1
                calls[method+'_absent']+=int(root not in o.get('ranks',[]))
                calls[method+'_outside']+=o.get('outside',0)
    assert all(tuple(n.split('/')[:2]) in allowed for n in members)
    result=dict(systems=coverage,clocks=clocks,calls=calls,members=len(members),pilot_overlap_verified=len(prior),
                ranges=np.sum(budget,axis=0).tolist(),issues=issues,raw_issues=raw_issues)
    return cases,processed,raw,result

if __name__=='__main__':
    path=Path(sys.argv[1]);path.mkdir(exist_ok=True)
    print(json.dumps(verify(path,'--fetch' in sys.argv)[-1],indent=2))
