"""Offline replay and fail-closed qualification of the training inventory."""
from .mm09r import *
import numpy as np

COMMIT='1569e5b8922efcbdd4d5113d90d70df2ca03789e'
REG=Path('docs/research/MM09_RECEIPTS.json')

def digest(v):
    return sha(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode())

def verify(folder):
    receipts=json.loads(REG.read_text())
    rows={}; budget=Counter(requests=2,received=1360602,debit=1360602); reasons=Counter(); files=Counter()
    seen={}; qual=[]; lat=[]; counts=[]; masks=Counter()
    def claim(s,j):
        assert seen.setdefault(s,j)==j,(s,j,seen[s])
    for shard in range(-1,12):
        name='pin' if shard<0 else f'shard-{shard}'
        path=folder/(name+'.zip')
        assert sha(path.read_bytes())==receipts[name]['sha256']
        with zipfile.ZipFile(path) as z:
            assert z.testzip()==None and z.namelist()==[f'r{shard}.json']
            r=json.loads(z.read(z.namelist()[0]))
        assert r['complete'] and r['commit']==receipts[name]['commit'] and r['shard']==shard
        assert r['received']<=r['debit']<=(20000000 if shard<0 else 48000000)
        assert r['expanded']<=(4000000 if shard<0 else 400000000) and r['requests']<=550
        for k in ('debit','expanded','received','requests','retries'):budget[k]+=r[k]
        if shard<0:
            pin=r
            assert r['metadata']==old.META_DIGEST and r['manifest']==PIN
            continue
        assert r['central']==pin['central'] and len(r['episodes'])==5
        if 'unreported_max' in r:
            assert r['initial_sha256']==json.loads(Path('docs/research/MM09_INITIAL.json').read_text())[name]['sha256']
            for k,v in zip(['unobserved_debit_cap','unobserved_request_cap','unobserved_expanded_cap'],r['unreported_max']):
                budget[k]+=v
        for idx,e in enumerate(r['episodes'],5*shard+1):
            d=pin['train'][idx-1]
            assert e['index']==idx==d['index'] and d['partition']=='train'
            v=e['items']
            assert Counter((i['folder'],i['key']) for i in v)==Counter((t,k) for t in neighborhood(d) for k in KEYS)
            for i in v:
                claim(('folder',i['folder']),idx)
                if 'sha256' in i:
                    assert i['crc_verified'] and i['bytes']<=5000000
                    claim(('sha',i['sha256']),idx)
                    files['hashed']+=1
                files[i.get('error','valid' if i.get('pass_clock') else 'clock_reject')]+=1
            paths,bins=choose(v,d,pin['blocked'])
            assert paths==e['selected']
            if not e['eligible']:
                reasons['no_both' if not any(paths) else 'no_pre' if not paths[0] else 'no_active' if not paths[1] else 'root_or_feature']+=1
                continue
            assert all(paths) and all(e['root_union'])
            members={i['path']:i for i in v if 'path' in i}
            for phase,pp in zip(e['features'],paths):
                a=[members[p] for p in pp]
                assert len({i['minute'] for i in a})==1 and all(i['pass_clock'] and not i['duplicates'] for i in a)
                claim(('minute',a[0]['minute']),idx)
                claim(('feature',digest(phase)),idx)
                files['cross_folder_phases']+=len(set(i['folder'] for i in a))>1
                files['constant_zero']+=a[0]['constant_zero_keys']
                files['metric_keys']+=a[0]['metric_keys']
                files['edges']+=len(phase['edges'])
                union=set().union(*(phase[k] for k in 'mlt'))
                assert d['root'] in union and all(s and '_' not in s for s in union)
                counts.append(len(union))
                masks.update(''.join(k for k in 'mlt' if s in phase[k]) for s in union)
            lat.append(e['extract_ms'])
            if idx==10 and shard==1 and r['seconds']>1200:
                reasons['after_deadline']+=1
                continue
            qual.append(idx)
            if idx not in old.PILOT:rows[idx]=(d['root'],e['features'])
    targets=Counter(root for root,_ in rows.values())
    ok=len(qual)>=48 and len(rows)>=44 and set(targets)==a7.SERVICES
    report=dict(gate=bool(ok),eligible=qual,fresh=len(rows),fresh_targets=targets,failed=[i for i in range(1,61) if i not in qual],
        reasons=reasons,budget=budget,files=files,phase_candidates=[min(counts),max(counts)] if counts else [],
        masks=masks,extract_ms=np.percentile(lat,[50,95]).tolist() if lat else [],digest=digest(rows))
    return report,rows

if __name__=='__main__':
    report,_=verify(Path(sys.argv[1]))
    print(json.dumps(report,indent=2))
