"""MM08-A5: bounded ZIP directory feasibility; never download full telemetry."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path,PurePosixPath
from collections import Counter
from urllib.request import Request,urlopen
from scripts.audits.mm_08_benchmark import metadata,save
from scripts.audits.mm_08_mendes_oracle import acquire,FILES
ARCHIVES={"tt_train_ticket_prepared.zip":(2765046425,"95401c21f5774741db3aed8906a71760"),"tt_train_ticket_failures.zip":(1383578795,"34c1f3473ff3845b61fa59d83ca1f6bd")}
CAP=8_000_000
class Reader:
    def __init__(self,url,size):
        self.url=url;self.size=size;self.pos=0;self.received=0;self.requests=0
    def tell(self):return self.pos
    def seekable(self):return True
    def seek(self,offset,whence=0):
        if whence not in (0,1,2):raise ValueError("whence")
        p=offset+(0 if whence==0 else self.pos if whence==1 else self.size)
        if p<0:raise ValueError("seek")
        self.pos=p;return p
    def read(self,n=-1):
        n=min(self.size-self.pos,n if n>=0 else self.size-self.pos)
        if n<=0:return b""
        if self.received+n>CAP or self.requests>=50:raise ValueError("Range budget")
        end=self.pos+n-1
        self.requests+=1
        with urlopen(Request(self.url,headers={"Range":f"bytes={self.pos}-{end}","Accept-Encoding":"identity","User-Agent":"MM08-A5-directory"}),timeout=30) as r:
            if r.status!=206 or r.headers.get("Content-Range")!=f"bytes {self.pos}-{end}/{self.size}":raise ValueError("Exact range unsupported, no full download")
            b=r.read(n+1)
        if len(b)!=n:raise ValueError("Range length")
        self.received+=n;self.pos+=n;return b
def category(name):
    n=name.lower()
    for m,pattern in [("metrics",r"metric|prometheus"),("logs",r"log"),("traces",r"trace|span"),("labels",r"label|inject|ground.?truth|schedule")]:
        if re.search(pattern,n):return m
    return "other"
def inventory(z):
    infos=z.infolist()
    if len(infos)>100000:raise ValueError("Member count cap")
    files=[i for i in infos if not i.is_dir()]
    unsafe=sum(bool(i.flag_bits&1) or PurePosixPath(i.filename).is_absolute() or ".." in PurePosixPath(i.filename).parts or "\\" in i.filename for i in infos)
    dup=len(infos)-len({i.filename for i in infos})
    counts=Counter();sizes=Counter();packed=Counter();examples={}
    for i in files:
        c=category(i.filename);counts[c]+=1;sizes[c]+=i.file_size;packed[c]+=i.compress_size
        if len(examples.setdefault(c,[]))<8:examples[c].append(dict(path=i.filename,bytes=i.file_size,compressed_bytes=i.compress_size))
    return dict(entries=len(infos),files=len(files),unsafe_or_encrypted=unsafe,duplicate_entries=dup,declared_uncompressed_bytes=sum(i.file_size for i in files),compressed_member_bytes=sum(i.compress_size for i in files),categories=dict(counts),category_uncompressed_bytes=dict(sizes),category_compressed_bytes=dict(packed),extensions=dict(Counter(PurePosixPath(i.filename).suffix.lower() for i in files)),largest_members=[dict(path=i.filename,bytes=i.file_size,compressed_bytes=i.compress_size) for i in sorted(files,key=lambda i:i.file_size,reverse=True)[:10]],examples=examples,nested_archives=sum(PurePosixPath(i.filename).suffix.lower() in (".zip",".gz",".7z",".rar",".tar") for i in files),directory_safety_pass=not unsafe and not dup)
def main(out):
    out.mkdir(parents=True,exist_ok=True);r=dict(scope="central directory only; no telemetry member reads, labels or scores",archives={},status="HOLD")
    try:
        m=metadata(22942816);assert m["id"]==22942816 and m["access"]=="open" and m["license"]=="cc-by-4.0"
        files={x["name"]:x for x in m["files"]}
        assert all(files[n]["bytes"]==s and files[n]["checksum"]=="md5:"+h for n,(s,h) in {**ARCHIVES,**FILES}.items())
        b={n:acquire(n,*FILES[n]) for n in ("README.md","SHA256SUMS.txt")}
        expected={"README.md":"1e4e6c392de20d5366537240e117162a4de4f3dad3d60d3d5c26bc254c01bf27","SHA256SUMS.txt":"595718f2b127f274ca7b6e31a83f9b25c562866d95cf7b8c7833ce8fc3dcbd63"}
        assert all(hashlib.sha256(v).hexdigest()==expected[n] for n,v in b.items())
        sums={}
        for line in b["SHA256SUMS.txt"].decode().splitlines():
            p=line.split(maxsplit=1)
            if len(p)==2:sums[PurePosixPath(p[1].strip().lstrip("*")).name]=p[0]
        for name,(size,md5) in ARCHIVES.items():
            x=dict(published_size=size,published_md5=md5,published_sha256=sums.get(name),full_archive_verified=False,member_crc_verified=False)
            reader=Reader("https://zenodo.org/records/22942816/files/"+name+"?download=1",size)
            try:
                with zipfile.ZipFile(reader) as z:x["directory"]=inventory(z)
                x["status"]="DIRECTORY_REVIEW"
            except Exception as e:x.update(status="HOLD",error=type(e).__name__+" "+str(e)[:180])
            finally:x.update(range_bytes=reader.received,range_requests=reader.requests);r["archives"][name]=x;save(out/"range.json",r)
        r["status"]="DIRECTORY_REVIEW" if any(x.get("directory",{}).get("directory_safety_pass") for x in r["archives"].values()) else "HOLD"
    except Exception as e:r["error"]=type(e).__name__+" "+str(e)[:180]
    save(out/"range.json",r);print(json.dumps(r,indent=2,allow_nan=False))
    return 0 if r["archives"] else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);raise SystemExit(main(p.parse_args().out))
