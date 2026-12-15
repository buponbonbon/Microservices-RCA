"""Diagnose missing raw log support and inspect ARMOR v2 interface without executing its code."""
import hashlib, io, re, zipfile
from pathlib import Path
from urllib.request import urlopen
from scripts.audits.mm_03c import pilot,cohort
from scripts.audits.mm_01b_features import acquire,times
import pyarrow.parquet as pq

def clock():
    cid='re2tt_ts-order-service_delay_1'
    assert cid in {c['case'] for c in cohort(Path('manifest.zip'))}
    path=acquire(dict(path=cid+'/logs.parquet',bytes=1509539,sha256='397c3fa4d2b7974f83f5b98b784f844e4081f946b1aecc48e68a15ee111a4eb4'))
    t=times(pq.read_table(path,columns=['timestamp']).to_pandas(),'logs')-pilot.index().loc[cid,'inject_time']
    print('TT timestamps relative to anchor',len(t),t.min(),t.max(),int(((t>=-120)&(t<0)).sum()),int(((t>=0)&(t<120)).sum()))

def artifact():
    for url in ['https://zenodo.org/records/21744694/files/ARMOR.zip?download=1','https://zenodo.org/api/records/21744694/files/ARMOR.zip/content']:
        try:
            with urlopen(url,timeout=60) as f: buf=f.read(175000001)
            assert len(buf)<=175000000 and hashlib.md5(buf).hexdigest()=='b0f1068c2a32d76f30630c6217cbaab0'
            break
        except Exception as e: print('Archive attempt',type(e).__name__,getattr(e,'code',''))
    else: raise RuntimeError('ARMOR v2 unavailable')
    print('Verified v2',len(buf),hashlib.sha256(buf).hexdigest())
    with zipfile.ZipFile(io.BytesIO(buf)) as z:
        for f in z.infolist():
            if f.file_size>500000 or not f.filename.endswith(('.py','.md','.yaml','.yml')) or '__MACOSX' in f.filename: continue
            code=z.read(f).decode('utf8','replace')
            print('source',f.filename,hashlib.sha256(code.encode()).hexdigest())
            keys=r'RCAEval|[Dd]ataset|input_dim|num_nodes|num_instances|load_data|window_size|n_node|\.np[yz]|\.pkl|^class |\.cuda\('
            # Interface line numbers and flags only, no source redistribution.
            for i,line in enumerate(code.splitlines()):
                if re.search(keys,line):
                    print(i+1,sorted(set(re.findall(keys,line))))
if __name__=='__main__':
    clock()
    artifact()
