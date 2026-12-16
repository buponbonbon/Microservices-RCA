"""Training input support. No calls to reference methods and no scoring."""
from pathlib import Path
from collections import Counter
from .mm09_verify import verify
from .mm09_compare import adapter,frames
import pandas as pd
import json,sys

def summarize(folder):
    report,rows=verify(folder)
    assert report['gate']
    result=Counter()
    for i,(root,pair) in rows.items():
        if i<=20:continue
        direct=frames(pair)
        d=adapter(pair)
        pd.testing.assert_frame_equal(d['metric'].iloc[::15],direct['metric'])
        result['eligible']+=1
        result['root_finite_metric']+=int(direct['metric'].filter(regex='^'+root+'_').notna().all().all())
        for key,suffix in [('logts','logs'),('tracets_lat','duration'),('tracets_err','error')]:
            ts=d[key]
            col=root+'_'+suffix
            result[key+'_schema_absent']+=int(col not in ts)
            for phase,sub in [('pre',ts[ts.time<0]),('during',ts[ts.time>=0])]:
                result[key+'_'+phase+'_any']+=int(col in ts and sub[col].notna().any())
            if key.startswith('trace') and col in ts:
                filled=ts[col].ffill().fillna(0)
                result[key+'_filled_active_constant']+=int(filled[ts.time>=0].nunique()==1)
                result[key+'_copied_pre']+=int(ts[col][ts.time<0].notna().any() and
                     ts[col][ts.time>=0].isna().all() and filled[ts.time>=0].eq(filled.iloc[11]).all())
                result[key+'_constant_both_after_fill']+=int(filled.nunique()==1)
        # The reference methods get no explicit trace-volume channel.
        result['pre_trace_count_observed']+=int(root in pair[0]['t'])
        result['during_trace_count_observed']+=int(root in pair[1]['t'])
    return dict(result)
if __name__=='__main__':print(json.dumps(summarize(Path(sys.argv[1])),indent=2))
