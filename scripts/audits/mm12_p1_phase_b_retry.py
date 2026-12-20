"""Bounded Phase B retry. Network concurrency only. Immutable initial smoke snapshot."""
import gc
import json
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import requests

from scripts.audits.mm12_p1_phase_b_io import (
    BASE, BUDGET, OUT, REV, SCREEN, SMOKE, STOP_BYTES, TASKS, configure,
    guard, paths, require, rss, verify_file,
)
from scripts.audits.mm12_p1_phase_b_smoke import numeric_extract

INV = SCREEN["inventory"]
SIZES = INV["task_bytes"]
UNCACHED = sorted(set(TASKS) - set(SMOKE), key=lambda t: (SIZES[t], t))
FRESH = tuple(UNCACHED[i] for i in (12, 36, 61))
SNAPSHOT = OUT.parent / "mm12_p1_initial_smoke"
RETRY = OUT.with_name("MM12_P1_RETRY_SMOKE.json")
WORKERS = 6


def snapshot():
    SNAPSHOT.mkdir(exist_ok=True)
    for f in (OUT, OUT.with_name("MM12_P1_RESULTS.json"), OUT.with_name("MM12_P1_DECISION.md")):
        dest = SNAPSHOT / f.name
        if not dest.exists():
            with dest.open("xb") as out:
                out.write(f.read_bytes())
        require(dest.read_bytes() == f.read_bytes(), "initial smoke changed")


class Network:
    """A session per worker, with a common, one-way throttle on retries and new work."""
    def __init__(self, start):
        self.start = start
        self.local = threading.local()
        self.cv = threading.Condition()
        self.active = 0
        self.limit = WORKERS
        self.stats = Counter()

    def request(self, task, name, path):
        if not hasattr(self.local, "session"):
            session = self.local.session = requests.Session()
            session.verify = "/etc/ssl/certs/ca-certificates.crt"
            session.headers.update({"Accept-Encoding": "identity", "Connection": "keep-alive"})
        size = SCREEN["files"][f"RCA100/cases/{task}/{name}"]["rawSize"]
        part = path.with_suffix(path.suffix + ".retry-part")
        require(not path.exists() and not part.exists(), "unexpected cache hit")
        url = BASE + "cases/" + task + "/" + name
        for attempt in range(5):
            with self.cv:
                self.cv.wait_for(lambda: self.active < self.limit)
                self.active += 1
            delay = 2**attempt
            try:
                require(time.time() < self.start + BUDGET - 65, "network deadline")
                with self.local.session.get(url, stream=True, timeout=(10, 50)) as response:
                    code = response.status_code
                    with self.cv:
                        self.stats[str(code)] += 1
                        if code == 429 or 500 <= code <= 599:
                            self.limit = 2
                    if code == 429 or 500 <= code <= 599:
                        retry = response.headers.get("Retry-After", "")
                        if retry.isdigit():
                            delay = max(delay, int(retry))
                    else:
                        response.raise_for_status()
                        require(code == 200, "unexpected HTTP response")
                        count = 0
                        with part.open("xb") as stream:
                            for chunk in response.iter_content(256 * 1024):
                                count += len(chunk)
                                require(count <= size and time.time() < self.start + BUDGET,
                                        "download cap")
                                stream.write(chunk)
                        require(count == size, "truncated file")
                        part.rename(path)
                        return count
            except (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError):
                with self.cv:
                    self.stats["transport_error"] += 1
                if attempt == 4:
                    raise
            finally:
                with self.cv:
                    self.active -= 1
                    self.cv.notify_all()
                part.unlink(missing_ok=True)
            require(time.time() + delay < self.start + BUDGET, "retry deadline")
            time.sleep(delay)
        raise RuntimeError("retry budget exhausted")

    def download(self, tasks):
        guard(self.start, sum(SIZES[t] for t in tasks))
        pending = []
        for t in tasks:
            for name, dest in paths(t).items():
                dest.parent.mkdir(exist_ok=True)
                require(not dest.exists(), "network timing requires uncached files")
                pending.append((t, name, dest))
        pending.sort(key=lambda x: -SCREEN["files"][f"RCA100/cases/{x[0]}/{x[1]}"]["rawSize"])
        before = time.perf_counter()
        with ThreadPoolExecutor(max_workers=self.limit) as pool:
            jobs = [pool.submit(self.request, *args) for args in pending]
            try:
                size = sum(job.result() for job in jobs)
            except BaseException:
                for job in jobs:
                    job.cancel()
                raise
        elapsed = time.perf_counter() - before
        return dict(network_download_seconds=elapsed, downloaded_bytes=size,
                    http_cumulative=dict(self.stats), worker_limit=self.limit)


def verify(task):
    start = time.perf_counter()
    files = {n: verify_file(p, SCREEN["files"][f"RCA100/cases/{task}/{n}"])
             for n, p in paths(task).items()}
    gc.collect()
    return dict(files=files, integrity_seconds=time.perf_counter()-start)


def measure(start):
    configure()
    snapshot()
    doc = json.loads(OUT.read_bytes())
    require(doc["commit"] == REV and set(doc["cases"]) == set(SMOKE), "smoke provenance")
    result = dict(start_epoch=start, cached=SMOKE, fresh=FRESH, cases={}, workers_initial=WORKERS)
    for t in SMOKE:
        row = verify(t)
        require(row["files"] == doc["cases"][t]["files"], "cached data changed")
        result["cases"][t] = row
    result.update(Network(start).download(FRESH))
    print("network", result["network_download_seconds"], result["http_cumulative"], flush=True)
    RETRY.write_text(json.dumps(result, indent=2) + "\n")
    for t in FRESH:
        result["cases"][t] = verify(t)
    for t in SMOKE + FRESH:
        guard(start)
        row = result["cases"][t]
        tic = time.perf_counter()
        row["projection_check"] = numeric_extract(t)
        gc.collect()
        row["local_parse_and_redact_seconds"] = time.perf_counter()-tic
        row["peak_rss_bytes"] = rss()
        print(t, row["local_parse_and_redact_seconds"], rss(), flush=True)
        RETRY.write_text(json.dumps(result, indent=2) + "\n")


def warm_probe():
    from scripts.audits.mm12_p1_phase_b_io import timed, read_once
    configure()
    result = json.loads(RETRY.read_bytes())
    original = json.loads((SNAPSHOT / OUT.name).read_bytes())
    for task in SMOKE:
        result["cases"][task]["io_ns_prior_session"] = original["cases"][task]["io_ns"]
    for task in FRESH:
        guard(result["start_epoch"])
        files = paths(task)
        row = result["cases"][task]
        start = time.perf_counter()
        row["io_ns"] = timed(lambda: read_once(files))
        row["io_with_warmup_seconds"] = time.perf_counter() - start
        row["io_peak_rss_bytes"] = rss()
        print(task, row["io_with_warmup_seconds"], flush=True)
        RETRY.write_text(json.dumps(result, indent=2) + "\n")


def project(d, elapsed):
    cases = d["cases"]
    require(set(cases) == set(SMOKE + FRESH), "smoke cohort")
    require(all(len(cases[t]["io_ns"]) == 30 for t in FRESH), "missing warm I/O measurements")
    raw = sum(SIZES[t] for t in cases)
    remaining = INV["raw_telemetry_bytes"] - raw
    new = d["downloaded_bytes"]
    require(new == sum(SIZES[t] for t in FRESH), "cache in network estimate")
    def local(field):
        return sum(row[field] for row in cases.values())
    costs = dict(network=remaining/new*d["network_download_seconds"],
                 integrity=remaining/raw*local("integrity_seconds"),
                 parse_and_redact=remaining/raw*local("local_parse_and_redact_seconds"),
                 warm_file_decode=remaining/new*sum(cases[t]["io_with_warmup_seconds"] for t in FRESH))
    peak = max(max(r["peak_rss_bytes"], r.get("io_peak_rss_bytes", 0)) for r in cases.values())
    disk = INV["planned_disk_bytes"]
    assumed = 900
    total = elapsed + sum(costs.values()) + assumed
    return dict(local_parse_and_redact_seconds=local("local_parse_and_redact_seconds"),
                local_integrity_seconds=local("integrity_seconds"), peak_rss_bytes=peak,
                remaining_bytes=remaining, raw_payload_bytes=raw, planned_disk_bytes=disk,
                remaining_components_seconds=costs,
                elapsed_time_already_spent_in_current_run=elapsed,
                projected_remaining_ingestion_and_parse_time_for_remaining_cases=sum(costs.values()),
                phase_a_modeling_and_aggregation_seconds_unmeasured=assumed,
                total_wall_seconds=total,
                passed=total <= BUDGET and peak <= 4_000_000_000 and disk < STOP_BYTES)


def check():
    d = json.loads(RETRY.read_bytes())
    require("projection" not in d, "already decided")
    d["raw_allocated_bytes"] = guard(d["start_epoch"])
    d["projection"] = project(d, time.time() - d["start_epoch"])
    RETRY.write_text(json.dumps(d, indent=2) + "\n")
    print(d["projection"], flush=True)
    return d


def ingest(d):
    configure()
    start = d["start_epoch"]
    p = d["projection"]
    require(p["passed"] and p == project(d, p["elapsed_time_already_spent_in_current_run"]),
            "retry not approved")
    doc = dict(start_epoch=start, commit=REV, source=BASE, retry=RETRY.name,
               initial_snapshot=str(SNAPSHOT.relative_to(OUT.parent)),
               cases=d["cases"], batches=[])
    network = Network(start)
    network.limit = d["worker_limit"]
    todo = [t for t in TASKS if t not in doc["cases"]]
    for i in range(0, len(todo), 12):
        chunk = todo[i:i+12]
        batch = network.download(chunk)
        doc["batches"].append(dict(task_ids=chunk, **batch))
        for t in chunk:
            guard(start)
            doc["cases"][t] = verify(t)
        doc["raw_allocated_bytes"] = guard(start)
        doc["peak_rss_bytes"] = rss()
        doc["elapsed_s"] = time.time() - start
        OUT.write_text(json.dumps(doc, indent=2) + "\n")
        print(len(doc["cases"]), batch, doc["elapsed_s"], flush=True)
    require(set(doc["cases"]) == set(TASKS), "incomplete")
