"""OR-04 read-only reanalysis; no execution of package/test code or validation data."""
import argparse, collections, hashlib, json, zipfile
from pathlib import Path
DIGESTS={"or01":"c10491143b820aa64037c9dd2c7d215c785b0d489e75659df08566b0009a0866","or02":"9ac5c5fdc49c774cc759673b643478169f95c0e969acb49770b2fbe1af2b05da","or03":"944d7b68102d14ec9f33523148db8bc5740918515bcb437c19305b4c18dde917"}
OLD,NEW="3.13.14","3.14.6"
VALID={"PASS","IMPORT_FAILURE","API_FAILURE"}
def read(root,key,member):
    p=root/(key+"-evidence.zip")
    if hashlib.sha256(p.read_bytes()).hexdigest()!=DIGESTS[key]:raise ValueError("Digest mismatch: "+key)
    with zipfile.ZipFile(p) as z:
        if z.testzip() is not None:raise ValueError("ZIP CRC failure")
        return json.loads(z.read(member))
def main(root):
    ledger=read(root,"or03","or03/OR-03_runs.json")
    sample=read(root,"or02","or02/OR-02_frozen_sample.json")
    prior=read(root,"or01","or01/OR-01_matched_transitions.json")
    ids={p["pair_id"] for p in sample}; assert len(ids)==16 and len(ledger)==64 and len(prior)==11417
    index={(r["pair_id"],r["version"],r["rep"]):r for r in ledger}
    assert len(index)==64 and set(index)=={(i,v,k) for i in ids for v in (OLD,NEW) for k in (1,2)}
    targets=[]
    for i in sorted(ids):
        a,b,c,d=[index[i,v,k] for v in (OLD,NEW) for k in (1,2)]
        assert a['status']==b['status']=='PASS' and c['status']==d['status'] and c['status'] in VALID
        assert all(r['steps']['pip_check']['exit_code']==0 for r in (a,b,c,d))
        assert all((r['steps']['import']['exit_code']==0)==(r['status']!='IMPORT_FAILURE') for r in (a,b,c,d))
        assert all(('api' in r['steps'])==(r['status']!='IMPORT_FAILURE') for r in (a,b,c,d))
        targets.append(c)
    n=len(targets);fail=sum(r['status']!='PASS' for r in targets);api_eligible=sum(r['status']!='IMPORT_FAILURE' for r in targets)
    # Reuse refers to accepting earlier full runtime PASS, not reuse of verified artifact bytes.
    policies={}
    for name in ('wheel_or_metadata_only','import_gate','runtime_key_retest_all'):
        reuse=[r for r in targets if name=='wheel_or_metadata_only' or (name=='import_gate' and r['status']!='IMPORT_FAILURE')]
        imports=n if name!='wheel_or_metadata_only' else 0
        api=api_eligible if name=='runtime_key_retest_all' else 0
        wrong=sum(r['status']!='PASS' for r in reuse)
        policies[name]={'n':n,'reuse_full_pass':len(reuse),'false_reuse':wrong,'false_reuse_over_reused':wrong/len(reuse) if reuse else None,'missed_failure_fraction':wrong/fail if fail else None,'detected_failures':fail-wrong,'import_probes':imports,'api_probes':api,'runtime_probe_count':imports+api,'probe_count_saved_vs_full':n+api_eligible-imports-api}
    eligible=[r for r in prior if r['source']=='pass' and r['wheels']=='same' and r['from_python']==13 and r['to_python']==14]
    assert len({r['pair_id'] for r in eligible})==len(eligible) and ids<={r['pair_id'] for r in eligible}
    packages={p for s in sample for p in s['family'].split('/')};families={s['family'] for s in sample}
    groups={'all':eligible,'excluding_or03_pairs':[r for r in eligible if r['pair_id'] not in ids],'excluding_or03_families':[r for r in eligible if r['family'] not in families],'disjoint_direct_packages':[r for r in eligible if not set(r['family'].split('/'))&packages]}
    def counts(rows):return {'n':len(rows),'historical_outcomes':dict(collections.Counter(r['target'] for r in rows)),'families':dict(sorted(collections.Counter(r['family'] for r in rows).items()))}
    # Outcome-blind candidate selection: deterministic lexical IDs per family, no target label selection.
    # Not a holdout: target outcomes are already public/observed in development.
    remaining=groups['excluding_or03_pairs'];candidate=[]
    for f in sorted({r['family'] for r in remaining}):
        subset=sorted((r for r in remaining if r['family']==f),key=lambda r:r['pair_id'])[:8]
        candidate.extend({'pair_id':r['pair_id'],'family':f,'from_python':13,'to_python':14} for r in subset)
    return {'source_sha256':DIGESTS,'or03_pairs':n,'or03_target_failures':fail,'policies':policies,'cohort_support':{k:counts(v) for k,v in groups.items()},'by_family':{f:counts([r for r in eligible if r['family']==f]) for f in sorted({r['family'] for r in eligible})},'candidate_not_approved':candidate,'candidate_n':len(candidate),'candidate_note':'outcome-blind within already inspected development ledger; not independent validation; no raw closure/artifact eligibility checked','runtime_cost_measured':False,'new_package_executions':0,'validation_records_evaluated':0,'scientific_gate':'HOLD'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.write_text(json.dumps(main(a.input),indent=2,allow_nan=False)+'\n')
