"""Recover only specific obstructed clocks, never infer timestamps."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from scripts.audits import mm_03c as m
original=m.source.cut
original_plan=m.plan

def sorted_cut(d,a,metric=False):
    t=pd.to_numeric(d.time,errors='coerce')
    blank=d.isna().all(axis=1)
    print('clock',metric,len(d),'nonfinite',int((~np.isfinite(t)).sum()),'blank',int(blank.sum()),
          'reversals',int((t.diff()<0).sum()),'duplicates',int(t.duplicated().sum()),flush=True)
    d=d[~blank].copy()
    d['time']=pd.to_numeric(d.time,errors='coerce')
    if not np.isfinite(d.time).all():
        if not metric: raise ValueError('unresolved missing timestamp')
        d=d[np.isfinite(d.time)]
        inside=d.time.between(a-120,a+120,inclusive='left')
        grid=np.sort(d.time[inside].to_numpy())
        print('sensitivity only, timed observations',len(grid),flush=True)
        if not np.array_equal(grid,np.arange(a-120,a+120)): raise ValueError('Incomplete exact 1Hz grid')
    d=d.drop_duplicates().sort_values('time',kind='stable')
    inside=d.time.between(a-120,a+120,inclusive='left')
    if d.time[inside].duplicated().any(): raise ValueError('conflicting timestamp')
    return original(d,a,metric)

def only_blocked(path,shard,idx):
    return [c for c in original_plan(path,shard,idx) if c['case'] in {'re2ob_checkoutservice_mem_2'}]

if __name__=='__main__':
    m.source.cut=sorted_cut
    m.plan=only_blocked
    m.main(Path(sys.argv[1]),3,Path(sys.argv[2]))
