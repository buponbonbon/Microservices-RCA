"""Training only observable support and potential shortcut audit, no fitted parameters."""
import json,sys
from collections import Counter
from pathlib import Path
import numpy as np
from .mm09_verify import verify
from .mm09_compare import roster

def inspect(folder):
    rep,rows=verify(folder)
    assert rep['gate']
    table=[]
    for i,(root,pair) in sorted(rows.items()):
        a,b=pair
        names=roster(pair)
        disappears=set(a['t'])-set(b['t'])
        incoming={v for u,v,w in a['edges']}
        senders={u for u,v,w in a['edges'] if v==root}
        eligible={u for u,v,w in a['edges'] if v!=root}&{u for u,v,w in b['edges'] if v!=root}
        table.append(dict(index=i,root=root,pre_trace=root in a['t'],active_trace=root in b['t'],
                   active_log=root in b['l'],trace_disappear=len(disappears),lost_target=root in disappears,
                   silent=len(set(names)-set(b['t'])),incoming=root in incoming,sibling_exposure=bool(senders&eligible)))
    def distribution(x):
        return {str(k):v for k,v in sorted(Counter(x).items())}
    info={}
    for label,t in [('all',table),('forward',[d for d in table if d['index']>20])]:
        info[label]=dict(n=len(t),targets=distribution(d['root'] for d in t),
           disappeared=distribution(d['trace_disappear'] for d in t),silent=distribution(d['silent'] for d in t),
           uniquely_disappearing_root=sum(d['lost_target'] and d['trace_disappear']==1 for d in t),
           **{k:sum(d[k] for d in t) for k in ['pre_trace','active_trace','active_log','incoming','sibling_exposure']})
    for j,phase in enumerate(['pre','active']):
        samples=[v for root,pair in rows.values() for v in pair[j]['t'].values()]
        zero=Counter(k for root,pair in rows.values() for k,v in pair[j]['m'][root].items() if not any(v))
        info[phase]=dict(flag_or_status=sum(sum(v['error']) for v in samples),
            spans=sum(sum(v['count']) for v in samples),root_zero=dict(zero))
    return info
if __name__=='__main__':print(json.dumps(inspect(Path(sys.argv[1])),indent=2))
