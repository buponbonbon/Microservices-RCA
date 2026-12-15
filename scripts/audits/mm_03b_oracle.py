"""Read-only label-aware oracle upper bound for convex fusion; never train on oracle weights."""
import argparse,json
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
try:
    from scripts.audits.mm_03b_gated import load,inputs
except ModuleNotFoundError:
    from mm03b_gated import load,inputs
def audit(cs,e):
    r={x['case']:x['rank'] for x in e['ledger'] if x['mode']=='CONFLICT_GATE' and x['seed']==17 and x['regime']=='clean'}
    rows=[]
    for c in cs:
        E,p,*_=inputs(c['rows']); E=E[:,p]; k=c['root']; other=np.delete(E,k,axis=0); n=E.shape[1]
        opt=linprog([0]*n+[-1],A_ub=np.column_stack([other-E[k],np.ones(len(other))]),b_ub=np.zeros(len(other)),A_eq=[[1]*n+[0]],b_eq=[1],bounds=[(0,1)]*n+[(None,None)],method='highs')
        assert opt.success
        rows.append({'case':c['case'],'system':c['system'],'gate_rank':r[c['case']],'torai_rank':c['official']['TORAI'],'best_convex_margin':float(opt.x[-1]),'strict_top1_feasible':bool(opt.x[-1]>1e-8)})
    return rows
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--evidence',type=Path,required=True);a=p.parse_args()
    e=json.loads(a.evidence.read_text());e['oracle_convex_diagnostic']=audit(load(a.input),e)
    a.evidence.write_text(json.dumps(e,indent=2,allow_nan=False)+'\n')
