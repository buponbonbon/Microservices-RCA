"""Pinned, one-case-at-a-time RCA100 ingestion. Receipts never contain payloads."""
import gc
import hashlib
import json
import os
import resource
import subprocess
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from scripts.audits.mm12_p1_phase_a import (
    ROOT, FILES, SIZE, FOLDS, REV, verify_design, verify_screen, require, sha,
)
from scripts.audits.mm12_p1_preflight import BASE, git_id, is_lfs_pointer

RAW = ROOT / "data/raw/mm12_p1_telemetry"
OUT = ROOT / "docs/research/MM12_P1_TELEMETRY_MANIFEST.json"
SMOKE = ("t084", "t063", "t062")  # min, median, max by locked payload size
DESIGN = json.loads(FOLDS.read_bytes())
SCREEN = json.loads(SIZE.read_bytes())
TASKS = DESIGN["cohort"]["task_ids"]
STOP_BYTES = 4_700_000_000
BUDGET = 3600
CLOCK = time.perf_counter_ns


def rss():
    return max(resource.getrusage(r).ru_maxrss for r in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)) * 1024


def guard(start, extra=0):
    used = sum(p.stat().st_blocks * 512 for p in RAW.rglob("*")) if RAW.exists() else 0
    # Reserve 100 MB for code, receipts and Git objects outside the raw tree.
    require(used + extra + 100_000_000 < STOP_BYTES, "disk hard stop")
    require(time.time() - start < BUDGET and rss() < 4_000_000_000, "time or memory hard stop")
    return used


def configure():
    verify_design(DESIGN)
    verify_screen(SCREEN, DESIGN)
    require(RAW.resolve() == RAW, "redirected cache")
    subprocess.run(["git", "check-ignore", "-q", str(RAW / "probe")], cwd=ROOT, check=True)
    os.sched_setaffinity(0, {0})
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    limit = 3_900_000_000
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))


def paths(task):
    require(task in TASKS, "unlocked task")
    folder = RAW / task
    require(folder.resolve() == folder, "redirected case")
    return {name: folder / name for name in FILES}


def verify_file(path, meta):
    require(path.resolve() == path and path.stat().st_size == meta["rawSize"], "size mismatch")
    with path.open("rb") as src:
        require(not is_lfs_pointer(src.read(256)), "LFS pointer")
        src.seek(0)
        digest = hashlib.file_digest(src, "sha256").hexdigest()
    size = meta["rawSize"]
    if meta["storedExternally"]:
        # The pinned OID identifies the canonical Git LFS pointer, not the parquet.
        body = f"version https://git-lfs.github.com/spec/v1\noid sha256:{digest}\nsize {size}\n".encode()
        method = "SHA256_BOUND_TO_LFS_POINTER_GIT_OID"
    else:
        body = path.read_bytes()
        method = "GIT_BLOB_OID"
    require(len(body) == meta["size"] and git_id(b"blob", body).hex() == meta["oid"],
            "upstream Git object mismatch")
    if path.suffix == ".json":
        json.loads(body)
        rows = None
    else:
        table = pq.ParquetFile(path, page_checksum_verification=True)
        rows = sum(batch.num_rows for batch in table.iter_batches(8192, use_threads=False))
        require(rows == table.metadata.num_rows, "truncated parquet")
    return dict(sha256=digest, bytes=size, git_oid=meta["oid"], verified_by=method, rows=rows)


def acquire(task, start):
    members = paths(task)
    expected = SCREEN["inventory"]["task_bytes"][task]
    guard(start, expected)
    (RAW / task).mkdir(parents=True, exist_ok=True)
    metadata = {n: SCREEN["files"][f"RCA100/cases/{task}/{n}"] for n in FILES}
    cmd = ["curl", "-q", "--parallel", "--parallel-max", "7"]
    fetched = 0
    for name, path in members.items():
        if path.exists():
            continue
        if fetched:
            cmd.append("--next")
        cmd += ["--silent", "--show-error", "--fail", "--max-time", "100",
                "--max-filesize", str(metadata[name]["rawSize"]), "--remove-on-error",
                "--output", str(path), BASE + "cases/" + task + "/" + name]
        fetched += 1
    before = CLOCK()
    if fetched:
        subprocess.run(cmd, check=True, timeout=min(130, BUDGET - (time.time() - start)))
    acquired = CLOCK()
    receipts = {n: verify_file(p, metadata[n]) for n, p in members.items()}
    gc.collect()
    return dict(files=receipts, downloaded=fetched, acquisition_s=(acquired-before)/1e9,
                integrity_s=(CLOCK()-acquired)/1e9, peak_rss_bytes=rss())


def download(stage, start):
    configure()
    require(stage in ("smoke", "full"), "stage")
    doc = json.loads(OUT.read_bytes()) if OUT.exists() else dict(
        start_epoch=start, commit=REV, source=BASE, sample=list(SMOKE), cases={})
    require(doc["start_epoch"] == start, "different clock origin")
    if stage == "full":
        require(doc["smoke"]["pass"] is True, "smoke not cleared")
    for t in SMOKE if stage == "smoke" else TASKS:
        if t in doc["cases"]:
            continue
        row = acquire(t, start)
        doc["cases"][t] = row
        doc["raw_allocated_bytes"] = guard(start)
        OUT.write_text(json.dumps(doc, indent=2) + "\n")
        print(len(doc["cases"]), t, row["acquisition_s"], row["integrity_s"], rss(), flush=True)


# Exact projection of the pipeline. Free text, names of metric entities and
# alert payloads are excluded. Integrity verification separately decodes all columns.
COLUMNS = {
    "metrics": ["time", "entity_id", "metric", "value"],
    "logs": ["_time_", "_pod_name_"],
    "traces": ["startTime", "endTime", "kind", "duration", "statusCode", "serviceName", "attributes"],
}


def batches(members):
    for key, cols in COLUMNS.items():
        f = pq.ParquetFile(members[key + ".parquet"])
        for batch in f.iter_batches(32768, columns=cols, use_threads=False):
            yield key, batch


def read_once(members):
    for n in ("task.json", "topology.json"):
        json.loads(members[n].read_bytes())
    return sum(batch.num_rows for _, batch in batches(members))


def timed(fn):
    for _ in range(5):
        fn()
    ns = []
    for _ in range(30):
        begin = CLOCK()
        fn()
        ns.append(CLOCK() - begin)
    return ns
