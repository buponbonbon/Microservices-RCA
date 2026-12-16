"""Mendes MM09A-R. Pinned metadata, member inventory and phase summaries only."""
import csv, hashlib, io, json, os, sys, time, zipfile, resource
from pathlib import Path
from collections import Counter, defaultdict
from scripts.audits import mm_09_actual_clock as old
from scripts.audits.mm_09_actual_clock import a6, a7, save, metadata

M,L,T = KEYS = ('metrics.json','logs.csv','traces.csv')
PIN='be25ba3a1008736f441edf2fe23c0e96d160a8d166c856c0419b5d64ec20a006'

def sha(b):
    return hashlib.sha256(b).hexdigest()

class Reader(a6.prev.Reader):
    """Prefetch consecutive selected local ZIP records. No neighboring payloads."""
    def __init__(self,prep):
        super().__init__('https://zenodo.org/records/22942816/files/'+a6.NAME+'?download=1',a6.prev.ARCHIVES[a6.NAME][0])
        self.cache=b''
        self.base=self.debit=self.expanded=self.retries=0
        self.limit,self.plain=(20000000,4000000) if prep else (48000000,400000000)
    def read(self,n=-1):
        n=min(self.size-self.pos,n if n>=0 else self.size-self.pos)
        if n<=0:return b''
        at=self.pos-self.base
        if 0<=at and at+n<=len(self.cache):
            self.pos+=n
            return self.cache[at:at+n]
        end=self.pos+n-1
        for attempt in range(2):
            if self.debit+n>self.limit or self.requests>=550:raise ValueError('budget')
            self.requests+=1
            self.debit+=n
            try:
                req=a6.prev.Request(self.url,headers={'Range':f'bytes={self.pos}-{end}','Accept-Encoding':'identity','User-Agent':'MM09R'})
                with a6.prev.urlopen(req,timeout=35) as r:
                    if r.status!=206 or r.headers.get('Content-Range')!=f'bytes {self.pos}-{end}/{self.size}':
                        raise ValueError('range refused')
                    b=r.read(n)
                    self.received+=len(b)
                    if len(b)!=n:raise IOError('short')
                self.pos+=n
                return b
            except OSError:
                if attempt:raise
                self.retries+=1
                time.sleep(5)
    def groups(self,items):
        batches=[]
        for i in sorted(items,key=lambda i:i.header_offset):
            if not batches or batches[-1][-1]._end_offset!=i.header_offset:
                batches.append([])
            batches[-1].append(i)
        for batch in batches:
            start=batch[0].header_offset
            size=batch[-1]._end_offset-start
            assert size<=sum(i.compress_size+4096 for i in batch)
            self.seek(start)
            self.cache=self.read(size)
            self.base=start
            yield batch
    def member(self,z,i,cap):
        self.expanded+=i.file_size
        assert self.expanded<=self.plain
        return a6.read(z,i,cap)

def neighborhood(d):
    assert d['partition']=='train' and d['index']<=60
    return sorted({d['pre']+60*k for k in range(-3,3)} | {d['active']+60*k for k in range(-1,4)})

def prepare(reader,z,other,groups):
    m=metadata(22942816)
    assert m['id']==22942816 and m['license']=='cc-by-4.0' and m['access']=='open'
    files={f['name']:f for f in m['files']}
    for n,(size,h) in {a6.NAME:a6.prev.ARCHIVES[a6.NAME],**a6.FILES}.items():
        assert files[n]['bytes']==size and files[n]['checksum']=='md5:'+h
    for n in ['README.md','SHA256SUMS.txt']:
        assert sha(a6.acquire(n,*a6.FILES[n]))==a6.EXPECTED[n]
    assert len(other)==103 and all(i.file_size<=256000 for i in other)
    hashes=[]; labels=[]; blocked=[]
    for batch in reader.groups(other):
        for i in batch:
            raw,v=reader.member(z,i,256000)
            hashes.append((v['path'],v['sha256']))
            name=Path(i.filename).name
            if a7.PAT.fullmatch(name):
                d=json.loads(raw)
                labels.append(d)
                blocked.extend(a7.interval(d,p) for p in ('fault','failure','recovery'))
                blocked.append((float(d['exclude_start_unix']),float(d['exclude_end_unix'])))
            if name=='excluded_windows.jsonl':
                for line in raw.splitlines():
                    if line.strip():
                        d=json.loads(line)
                        blocked.append((float(d['start_unix']),float(d['end_unix'])))
    assert sha(json.dumps(sorted(hashes),separators=(',',':')).encode())==old.META_DIGEST
    plan=[]
    for d in sorted(labels,key=lambda v:int(v['index'])):
        j=int(d['index'])
        a,b=a7.interval(d,'fault')
        pre,active=old.pick(sorted(groups),a,b,blocked)
        plan.append(dict(index=j,partition=old.split(j),root=d['service'],pre=pre,active=active,
                         fault_start=a,fault_end=b,supported_plan=True))
    assert sha((json.dumps(plan,indent=2)+'\n').encode())==PIN
    train=plan[:60]
    folders=[t for d in train for t in neighborhood(d) if t in groups]
    assert len(folders)==len(set(folders)) and max(folders)<plan[60]['pre']-600
    return dict(train=train,blocked=blocked,manifest=PIN,metadata=old.META_DIGEST)

def first(raw,k):
    if k==M:return float(next(iter(json.loads(raw).values()))[0][0])
    row=next(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    return float(row['timestamp_ms'])/1000 if k==L else float(row['startTime'])/1e6

def choose(items,d,blocked):
    bins=defaultdict(lambda:defaultdict(dict))
    for v in sorted(items,key=lambda v:v['folder']):
        if v.get('pass_clock'):
            bins[v['minute']][v['key']].setdefault(v['sha256'],v)
    complete={t:{k:next(iter(b[k].values())) for k in KEYS} for t,b in bins.items()
              if all(len(b.get(k,{}))==1 for k in KEYS)}
    a,b=d['fault_start'],d['fault_end']
    pre=[t for t in complete if a-600<=t and t+60<=a and not any(a7.overlaps(t,t+60,c,e) for c,e in blocked)]
    active=[t for t in complete if a<=t and t+60<=b]
    selected=[max(pre,default=None),min(active,key=lambda t:(abs(t+30-(a+b)/2),t),default=None)]
    return [[complete[t][k]['path'] for k in KEYS] if t!=None else [] for t in selected],{
        t:[len(b.get(k,{})) for k in KEYS] for t,b in sorted(bins.items())}

def unique(pairs):
    d=dict(pairs)
    if len(d)!=len(pairs):raise ValueError('duplicate metric key')
    return d

def summarize(raw):
    # Five-second aggregates. Absent channels never get created. Empty latency bins stay null.
    metrics,logs,traces=raw
    m={}; l=defaultdict(lambda:[0]*12); tr={}; ids={}; parents=[]
    for key,seq in json.loads(metrics,object_pairs_hook=unique).items():
        s=old.service(key)
        vals=[float(y) for x,y in sorted(seq,key=lambda p:float(p[0]))]
        m.setdefault(s,{})[key[len(s)+1:]]=[sum(vals[j:j+5])/5 for j in range(0,60,5)]
    for r in csv.DictReader(io.StringIO(logs.decode('utf-8-sig'))):
        l[r['container_name']][int(float(r['timestamp_ms'])/5000)%12]+=1
    for r in csv.DictReader(io.StringIO(traces.decode('utf-8-sig'))):
        s=r['serviceName']
        j=int(float(r['startTime'])/5000000)%12
        v=tr.setdefault(s,dict(count=[0]*12,error=[0]*12,duration=[0.]*12))
        v['count'][j]+=1
        v['error'][j]+=r['statusCode'].startswith(('4','5')) or r['responseFlags'] not in ('','-','0','None','null')
        v['duration'][j]+=a7.number(r['duration'])
        ids[r['traceID'],r['spanID']]=s
        parents.append(((r['traceID'],r['parentSpanID']),s))
    for v in tr.values():
        v['duration']=[x/n if n else None for x,n in zip(v['duration'],v['count'])]
    edges=Counter((ids[p],s) for p,s in parents if p in ids and ids[p]!=s)
    return dict(m=m,l=dict(l),t=tr,edges=[[u,v,n] for (u,v),n in sorted(edges.items())])

def episode(reader,z,groups,d,blocked,inventory=neighborhood):
    items=[]; data={}; names={}
    r=dict(index=d['index'],items=items,eligible=False)
    for t in inventory(d):
        infos=[groups[t][k] for k in KEYS if k in groups.get(t,{})]
        ok=[i for i in infos if i.file_size<=5000000]
        for k in KEYS:
            if groups.get(t,{}).get(k) not in ok:
                items.append(dict(folder=t,key=k,error='oversize' if k in groups.get(t,{}) else 'no_folder'))
        try:
            for batch in reader.groups(ok):
                for i in batch:
                    k=Path(i.filename).name
                    v=dict(folder=t,key=k)
                    items.append(v)
                    try:
                        raw,h=reader.member(z,i,5000000)
                        v.update(h)
                        minute=int(first(raw,k)//60)*60
                        if k==M:json.loads(raw,object_pairs_hook=unique)
                        # Old validator takes an anchor, not a lower bound. No timestamp is altered.
                        stats,svc=old.check(raw,k,minute+127)
                        v.update(stats,minute=minute)
                        if stats['pass_clock']:
                            names[i.filename]=svc
                            data[i.filename]=raw
                    except Exception as e:v['error']=type(e).__name__
        except Exception as e:
            for k in KEYS:
                if not any(x['folder']==t and x['key']==k for x in items):
                    items.append(dict(folder=t,key=k,error=type(e).__name__))
    paths,bins=choose(items,d,blocked)
    r.update(selected=paths,bins=bins)
    if all(paths):
        r['root_union']=[d['root'] in set.union(*(names[p] for p in phase)) for phase in paths]
        try:
            start=time.perf_counter()
            r['features']=[summarize([data[p] for p in phase]) for phase in paths]
            r['extract_ms']=(time.perf_counter()-start)*1000
            r['eligible']=all(r['root_union'])
        except Exception as e:r['feature_error']=type(e).__name__
    return r

def main(shard):
    assert __debug__ and -1<=shard<12
    out=Path('out'); out.mkdir(exist_ok=True)
    reader=Reader(shard==-1)
    res=dict(commit=os.environ.get('GITHUB_SHA'),shard=shard,episodes=[],complete=False)
    start=time.monotonic()
    def checkpoint():
        res.update(requests=reader.requests,retries=reader.retries,received=reader.received,
                   debit=reader.debit,expanded=reader.expanded,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   seconds=time.monotonic()-start)
        save(out/f'r{shard}.json',res)
    try:
        with zipfile.ZipFile(reader) as z:
            assert a6.prev.inventory(z)['directory_safety_pass']
            groups=defaultdict(dict); other=[]
            for i in z.infolist():
                if i.is_dir():continue
                match=a6.SNAP.fullmatch(i.filename)
                if match:groups[int(match[1])][match[2]]=i
                else:other.append(i)
            assert len(groups)==2422 and all(set(x)==a6.REQUIRED for x in groups.values())
            central=sha(json.dumps([(i.filename,i.CRC,i.compress_size,i.file_size,i.header_offset) for i in z.infolist()]).encode())
            res['central']=central
            if shard==-1:
                res.update(prepare(reader,z,other,groups))
            else:
                pin=json.loads(Path('pin/r-1.json').read_text())
                assert pin['complete'] and pin['manifest']==PIN and pin['central']==central and pin['commit']==os.environ.get('MM_PIN_COMMIT',res['commit'])
                for d in pin['train'][5*shard:5*shard+5]:
                    row=episode(reader,z,groups,d,pin['blocked'])
                    res['episodes'].append(row)
                    checkpoint()
                    print(d['index'],row['eligible'],reader.requests,reader.received,flush=True)
        res['complete']=True
    finally:
        checkpoint()
        print({k:v for k,v in res.items() if k not in ('episodes','train','blocked')})

if __name__=='__main__':main(int(sys.argv[1]))
