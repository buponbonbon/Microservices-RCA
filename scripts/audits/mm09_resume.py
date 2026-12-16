"""One bounded recovery of a timed out worker, conditional on auditable prior limits."""
import json, os, sys, time, zipfile
from pathlib import Path
from collections import defaultdict
import struct
from . import mm09r as base
from .mm09r import a6,save,sha

def groupsize(items):
    out=[]
    end=None
    for i in sorted(items,key=lambda x:x.header_offset):
        if end!=i.header_offset:out.append(0)
        end=i._end_offset
        out[-1]+=end-i.header_offset
    return out

def directory():
    zf=base.Reader(True)
    offset=zf.size-1500000
    zf.seek(zf.size-22)
    eocd=zf.read(22)
    assert eocd[:4]==b'PK\x05\x06'
    start=struct.unpack_from('<I',eocd,16)[0]
    assert start>=offset
    zf.seek(start)
    data=zf.read(zf.size-start)
    Path('pin/central.bin').write_bytes(data)
    print('metadata recovery',zf.requests,zf.debit,zf.received,sha(data))

def main(shard):
    assert 0<=shard<12 and shard!=1
    start=time.monotonic()
    out=Path('out')
    out.mkdir(exist_ok=True)
    pin=json.loads(Path('pin/r-1.json').read_text())
    assert pin['commit']=='1569e5b8922efcbdd4d5113d90d70df2ca03789e' and pin['manifest']==base.PIN
    part=pin['train'][shard*5:shard*5+5]
    reader=base.Reader(False)
    tail=Path('pin/central.bin').read_bytes()
    reader.cache=tail
    reader.base=reader.size-len(tail)
    result=dict(commit=os.environ.get("GITHUB_SHA"),shard=shard,complete=False)
    receipt=json.loads(Path('docs/research/MM09_INITIAL.json').read_text())[f'shard-{shard}']
    src=Path('initial.zip')
    assert sha(src.read_bytes())==receipt['sha256']
    with zipfile.ZipFile(src) as z:
        initial=json.loads(z.read(f'r{shard}.json'))
    assert not initial['complete'] and initial['commit']==pin['commit'] and len(initial['episodes'])==4
    result.update(episodes=initial['episodes'],initial_sha256=receipt['sha256'])
    reader.debit=initial['debit']
    reader.received=initial['received']
    reader.expanded=initial['expanded']
    reader.requests=initial['requests']
    reader.retries=initial['retries']
    def checkpoint():
        result.update(seconds=time.monotonic()-start,requests=reader.requests,received=reader.received,
                      expanded=reader.expanded,debit=reader.debit,retries=reader.retries)
        save(out/f'r{shard}.json',result)
    try:
        with zipfile.ZipFile(reader) as z:
            assert a6.prev.inventory(z)['directory_safety_pass']
            central=sha(json.dumps([(i.filename,i.CRC,i.compress_size,i.file_size,i.header_offset) for i in z.infolist()]).encode())
            assert central==pin['central']
            result['central']=central
            groups=defaultdict(dict)
            for i in z.infolist():
                m=a6.SNAP.fullmatch(i.filename)
                if m:groups[int(m[1])][m[2]]=i
            assert reader.requests==initial['requests'] and central==initial['central']
            # Only the fifth episode can have been in flight. Reserve every
            # possible HTTP attempt for that episode, including all retries.
            d=part[-1]
            before=[0,0,0]
            for t in base.neighborhood(d):
                items=[i for k,i in groups.get(t,{}).items() if k in base.KEYS and i.file_size<=5000000]
                blocks=groupsize(items)
                before[0]+=2*sum(blocks)
                before[1]+=2*len(blocks)
                before[2]+=sum(i.file_size for i in items)
            result['unreported_max']=before
            reader.debit+=before[0]
            reader.requests+=before[1]
            reader.expanded+=before[2]
            print('worst prior',reader.debit,reader.requests,reader.expanded,flush=True)
            assert reader.debit<=48000000 and reader.expanded<=400000000
            assert reader.expanded+before[2]<=400000000
            checkpoint()
            for d in part[4:]:
                if time.monotonic()-start>1000:break
                e=base.episode(reader,z,groups,d,pin['blocked'])
                result['episodes'].append(e)
                print(d['index'],e['eligible'],reader.requests,reader.received,reader.debit,flush=True)
                checkpoint()
            result['complete']=len(result['episodes'])==5
    finally:checkpoint()
if __name__=='__main__':
    j=int(sys.argv[1])
    main(j)
