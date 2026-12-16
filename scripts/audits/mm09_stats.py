"""Paired training-only inference with fixed denominators and stratification."""
from .mm09_model import *
from collections import Counter,defaultdict
from scipy.stats import binomtest

def score(r):
    return np.array([r==1, bool(r and r<=3),1/r if r else 0.],float)

def avg(values):
    return np.round(np.mean(values,axis=0),6).tolist() if len(values) else None

def paired(x,y):
    delta=x-y
    rng=np.random.default_rng(20261216)
    def bounds(a):
        dist=a[rng.integers(len(a),size=(10000,len(a)))].mean(1)
        return np.round(np.percentile(dist,[2.5,97.5]),6).tolist()
    wins,losses=int((delta>0).sum()),int((delta<0).sum())
    return dict(delta=float(delta.mean()),wins=wins,losses=losses,incident=bounds(delta),
                block=bounds(delta.reshape(4,10).mean(1)),
                exact_unadjusted=binomtest(wins,wins+losses).pvalue if wins+losses else 1.)

def analyze(folder,out):
    report,rows=verify(folder)
    assert report['gate']
    dev=sorted(i for i in rows if i>20)
    rankmap={}; top={}; models=[]; statuses=defaultdict(Counter); times=defaultdict(list)
    flips=Counter()
    def add(method,i,r,ranked,name):
        assert (method,i,r) not in rankmap and i in dev
        rankmap[method,i,r]=ranked
        top[method,i,r]=name
    for j in (1,2):
        result=json.loads((out/f'round{j}.json').read_text())
        models.extend(result['fits'])
        for i,r,m,q,t,seeds in result['ledger']:
            name=f'{j}_{m}'
            add(name,i,r,q,result['names'][str(i)][t])
            flips[name]+=len(set(seeds))>1
    for path in ('ease.json','official.json'):
        if not (out/path).exists():continue
        for row in json.loads((out/path).read_text()):
            m=row['method']
            add(m,row['index'],row['regime'],row['rank'],row.get('top'))
            statuses[m][row['status']]+=1
            times[m].append(row['ms'])
    methods=sorted(set(k[0] for k in rankmap))
    values={};perf={}
    for m in methods:
        perf[m]={}
        for r in STRESS:
            assert all((m,i,r) in rankmap for i in dev)
            v=values[m,r]=np.stack([score(rankmap.get((m,i,r))) for i in range(21,61)])
            perf[m][r]=avg(v)
        perf[m]['conditional']=avg([score(rankmap[m,i,'clean']) for i in dev])
    def order(m):
        return (perf[m]['clean'][0],perf[m]['clean'][2],sum(perf[m][r][0] for r in STRESS[1:]),-int(m[0]) if m[0].isdigit() else 0)
    best=lambda tag:max((m for m in methods if m.endswith('_'+tag) and '_Z_' not in m),key=order)
    candidate=best('FULL')
    refs=[best(tag) for tag in ('M','CONCAT','GRAPH','ADD','QUALITY','ML','MT','T','L')]
    controls=refs+[candidate.replace('FULL','ADD'),candidate.replace('FULL','GRAPH'),'1_H_REV','1_Z_equal']+list(statuses)
    contrast={m:{r:paired(values[candidate,r][:,0],values[m,r][:,0]) for r in STRESS} for m in dict.fromkeys(controls)}
    groups=defaultdict(list);errors=[];graph=Counter()
    for i in dev:
        root,pair=rows[i]
        pattern=''.join(str(int(root in p[k])) for p in pair for k in ('l','t'))
        groups[root].append(i)
        groups[pattern].append(i)
        groups['both' if pattern=='1111' else 'incomplete'].append(i)
        for j,p in enumerate(pair):
            graph[f'phase{j}_any_edge']+=bool(p['edges'])
            graph[f'phase{j}_incoming_root']+=any(v==root for u,v,w in p['edges'])
        if rankmap[candidate,i,'clean']!=1:
            errors.append(dict(i=i,root=root,pattern=pattern,top=top[candidate,i,'clean'],
                ranks={m:rankmap[m,i,'clean'] for m in [candidate,*refs[:4]]}))
    strata={g:dict(n=len(ii),metrics={m:avg([score(rankmap[m,i,'clean']) for i in ii])
              for m in dict.fromkeys([candidate,*refs,*statuses])}) for g,ii in groups.items()}
    enough=all(contrast[m]['clean']['delta']>0 for m in [*refs[:2],candidate.replace('FULL','ADD')])
    return dict(candidate=candidate,primary=refs[:2],pass_screen=enough,n=len(dev),planned=40,
                fits=len(models),seed_rank_disagreements=flips,status=statuses,graph=graph,
                ms={m:np.percentile(t,[50,95]).tolist() for m,t in times.items()},scores=perf,
                contrasts=contrast,strata=strata,errors=errors)

if __name__=='__main__':
    out=Path(sys.argv[2])
    a=analyze(Path(sys.argv[1]),out)
    (out/'summary.json').write_text(json.dumps(a,indent=2,allow_nan=False))
    print(a['candidate'],a['primary'],a['pass_screen'],a['graph'],a['status'])
    for m,v in a['scores'].items():print(m,v['clean'],*[v[r][0] for r in STRESS[1:]])
