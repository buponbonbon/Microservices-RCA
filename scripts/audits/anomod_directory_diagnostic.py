"""Diagnose failed inventory gate on the same verified AnoMod archive; no cap relaxation."""
import argparse
import hashlib
import json
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath
from scripts.audits import anomod_archive_probe as original
from scripts.audits.mm_02b_official import RangeZip

SHA="5086808ff4f2039b88c106cd996f4b9a7148675e20f66ee1718c511b95eb120a"
class DirectoryReader(RangeZip):
    def read(self,n=-1):
        remaining=min(self.size-self.pos,n if n>=0 else self.size-self.pos)
        if self.received+max(0,remaining)>8_000_000:raise ValueError("Central directory byte cap")
        return super().read(n)

def inspect_directory(z):
    infos=z.infolist()
    counts=Counter(i.filename for i in infos)
    duplicates={k:v for k,v in counts.items() if v>1}
    by_name=Counter(i.filename for i in infos if not i.is_dir())
    dup_files=sum(v>1 for v in by_name.values())
    size=sum(i.file_size for i in infos)
    unsafe=sum(bool(i.flag_bits&1) or PurePosixPath(i.filename).is_absolute() or ".." in PurePosixPath(i.filename).parts for i in infos)
    return dict(member_count=len(infos),unique_member_count=len(counts),duplicate_names=len(duplicates),duplicate_file_names=dup_files,duplicate_directory_only_names=sum(k not in by_name for k in duplicates),uncompressed_bytes=size,unsafe_members=unsafe,checks={"count":0<len(infos)<=100000,"unique":len(counts)==len(infos),"uncompressed_cap":size<=3_000_000_000,"safe":unsafe==0},top_level=dict(Counter("/".join(PurePosixPath(i.filename).parts[:2]) for i in infos if not i.is_dir()).most_common(30)),extensions=dict(Counter(PurePosixPath(i.filename).suffix.lower() for i in infos if not i.is_dir())))

def main(out,cache):
    out.mkdir(parents=True,exist_ok=True);cache.mkdir(parents=True,exist_ok=True)
    r=dict(scope="central directory diagnosis, original safety caps unchanged",prior_sha256=SHA,model_evaluation=False,raw_exported=False)
    try:
        m=original.metadata(original.RECORD)
        assert m["id"]==original.RECORD and m["license"]=="cc-by-4.0" and m["access"]=="open"
        assert m["files"]==[{"name":"AnoMod.zip","bytes":original.SIZE,"checksum":"md5:"+original.MD5}]
        reader=DirectoryReader(original.URL,original.SIZE)
        try:
            with zipfile.ZipFile(reader) as z:r["directory"]=inspect_directory(z)
            r["range_bytes"]=reader.received;r["range_requests"]=reader.requests
            r["full_archive_verified_this_run"]=False
        except Exception as exc:r["range_failure"]=type(exc).__name__+" "+str(exc)[:160]
        if "directory" not in r or all(r["directory"]["checks"].values()):
            p=cache/"AnoMod.zip";r["archive"]=original.obtain(p)
            if r["archive"]["sha256"]!=SHA:raise ValueError("Different archive bytes")
            with zipfile.ZipFile(p) as z:r["directory"]=inspect_directory(z)
            r["full_archive_verified_this_run"]=True
            if all(r["directory"]["checks"].values()):r["inventory"]=original.audit(p)
        r["status"]="SCHEMA_REVIEW" if r.get("inventory",{}).get("crc_ok") else "HOLD"
    except Exception as exc:r["status"]="HOLD";r["error"]=type(exc).__name__+" "+str(exc)[:200]
    original.save(out/"diagnostic.json",r);print(json.dumps(r,indent=2,allow_nan=False))
    return 0 if "directory" in r else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);p.add_argument("cache",type=Path);a=p.parse_args();raise SystemExit(main(a.out,a.cache))
