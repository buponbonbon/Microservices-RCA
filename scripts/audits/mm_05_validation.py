"""Validation only. No test loader. Retain all no-input cases."""
import sys
from pathlib import Path
from collections import Counter
import json,re
from scripts.audits import mm_03c as train

def validation_plan(path,shard,idx):
    with train.source.verified(path,train.source.MANIFEST_SHA) as z:
        m=json.loads(z.read('mm01/manifest.json'))
    assert m['revision']==train.REV
    rows=[r for r in m['split_manifest'] if r['split']=='validation' and r['dataset'].startswith('RE2-')]
    groups=sorted(set(r['group_hash'] for r in rows))
    assert len(groups)==22 and set(Counter(r['group_hash'] for r in rows).values())=={3}
    assert all(r['split']=='validation' for r in m['split_manifest'] if r['group_hash'] in groups)
    planned=[]
    for r in rows:
        if groups.index(r['group_hash'])%11!=shard:continue
        c=r['case'];t=idx.loc[c]
        assert re.fullmatch(r're2(ob|ss|tt)_[A-Za-z0-9.-]+_[a-z]+_[0-9]+',c)
        assert c.split('_')[1:3]==[t.root_cause_service,t.fault] and t.dataset==r['dataset']
        assert train.source.sha(('mm-split-v1|'+t.system+'|'+t.root_cause_service+'|'+t.fault).encode())==r['group_hash']
        assert float(t.inject_time).is_integer() and 1e9<t.inject_time<2e9
        planned.append(dict(r,system=t.dataset[-2:],anchor=int(t.inject_time),scenario=t.root_cause_service+'_'+t.fault,
                            logs=bool(t.has_logs),traces=bool(t.has_traces)))
    assert len(planned)==6
    print('validation inventory',shard,Counter((r['system'],r['logs'],r['traces']) for r in planned),flush=True)
    return planned

if __name__=='__main__':
    train.plan=validation_plan
    train.source.CAP=10000000
    train.main(Path(sys.argv[1]),int(sys.argv[2]),Path(sys.argv[3]))
