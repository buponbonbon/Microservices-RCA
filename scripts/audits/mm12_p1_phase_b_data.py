"""One-case RCA100 resolver. No names, timestamps, aliases or text in model inputs."""
import gc
import json
import re
import time
import unicodedata
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

from scripts.audits.mm12_p1_phase_b_io import (
    DESIGN, OUT, RAW, TASKS, batches, configure, guard, paths, require, rss, sha,
)
from scripts.audits.mm12_p1_phase_b_smoke import METRICS, outcome, peer, resolve, stamp
from scripts.audits.mm12_p1_preflight import DATA, verify_source

GROUP = {t: g for g, tasks in DESIGN["groups"].items() for t in tasks}
TRACE = np.dtype([("row", "<u4"), ("w", "i1"), ("u", "i1"), ("v", "i1"),
                  ("error", "i1"), ("latency", "<f8")])
CACHE = RAW / ".redacted"
SEEDS = (17, 29, 43)


def times(contract):
    a, b = (stamp(contract["alert_window"][k]) for k in ("start", "end"))
    require(a < b, "invalid clock")
    return 2*a-b, a, b


def source(task):
    return task["workspace"], task["region_id"]


def intervals(keys):
    windows, cuts = {}, defaultdict(list)
    for t in TASKS:
        d = json.loads(paths(t)["task.json"].read_bytes())
        require(d["task_id"] == t and d["task_version"] == "v1.1", "task identity")
        left, a, b = times(d)
        require(source(d) == source(keys[t]) and [a, b] == [
            stamp(keys[t]["time_range_" + k]) for k in ("start", "end")], "clock or source mismatch")
        windows[t] = left, a, b
    for t, u in combinations(TASKS, 2):
        if source(keys[t]) == source(keys[u]) and GROUP[t] != GROUP[u]:
            lo, hi = max(windows[t][0], windows[u][0]), min(windows[t][2], windows[u][2])
            if lo < hi:
                cuts[t].append((lo, hi))
                cuts[u].append((lo, hi))
    return windows, cuts


def normalized(text):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold()))


def terms(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from terms(v)
    elif isinstance(x, list):
        for v in x:
            yield from terms(v)
    elif isinstance(x, str):
        yield x


def audit_schema(topology, taxonomy):
    # The only text dictionary in the aggregator is the fixed metric allowlist.
    # Values, column positions and the model-facing schema are numeric.
    names = {normalized(e["name"]) for e in topology["entities"]}
    names.update(normalized(k) for k in terms(taxonomy))
    names.discard("")
    forbidden = {n for n in names if len(n) >= 3}
    for metric in METRICS:
        require(normalized(metric) not in forbidden, "unsafe metric code")
    return len(names)


def numeric_check(a):
    require(a.dtype.kind in "fiu" and not np.isinf(a).any(), "unexpected model field")


def read_case(t, window, cuts, taxonomy):
    files = paths(t)
    topology = json.loads(files["topology.json"].read_bytes())
    aliases = audit_schema(topology, taxonomy)
    codes, peers, owners, pods = resolve(t, topology)
    n = len(codes)
    require(0 < n < 128, "unsupported roster")
    left, a, b = window
    removed, outside, kept = Counter(), Counter(), Counter()
    metrics = defaultdict(list)
    logs = Counter()
    chunks = []
    offset = 0
    for key, batch in batches(files):
        if key == "metrics":
            ticks = batch[0].to_numpy() * 1000
        elif key == "logs":
            ticks = pc.cast(pc.cast(batch[0], pa.timestamp("ns", tz="UTC")), "int64").to_numpy()
        else:
            ticks = pc.cast(batch[0], "int64").to_numpy()
        accept = (ticks >= left) & (ticks < b)
        outside[key] += int((~accept).sum())
        before = int(accept.sum())
        for lo, hi in cuts:
            accept &= (ticks < lo) | (ticks >= hi)
        ix = np.flatnonzero(accept)
        removed[key] += before - len(ix)
        kept[key] += len(ix)
        for lo, hi in cuts:
            require(not np.any((ticks[ix] >= lo) & (ticks[ix] < hi)), "shared source interval")
        part = batch.take(ix)
        phase = (ticks[ix] >= a).astype(np.int8)
        if key == "logs":
            for w, pod in zip(phase.tolist(), part[1].to_pylist()):
                if pod in pods:
                    logs[pods[pod], w] += 1
        elif key == "metrics":
            for w, eid, metric, v in zip(phase.tolist(), *(c.to_pylist() for c in part.columns[1:])):
                if eid in owners and metric in METRICS and v is not None and np.isfinite(v):
                    metrics[owners[eid], w, METRICS[metric]].append(v)
        else:
            block = np.empty(len(ix), dtype=TRACE)
            used = 0
            for row, w, start, end, kind, dur, status, name, text in zip(
                    ix.tolist(), phase.tolist(), ticks[ix].tolist(),
                    *(c.to_pylist() for c in part.columns[1:])):
                if name not in codes:
                    continue
                u = codes[name]
                attrs = json.loads(text or "{}")
                v = peer(attrs, peers) if kind == "3" else None
                good = str(dur).isdigit() and str(end).isdigit() and int(end)-start == int(dur)
                err = outcome(attrs, status)
                block[used] = (offset+row, w, u, v if v is not None and v != u else -1,
                               int(err) if err is not None and good else -1,
                               int(dur) if good else np.nan)
                used += 1
            chunks.append(block[:used])
            offset += batch.num_rows
    trace = np.concatenate(chunks) if chunks else np.empty(0, dtype=TRACE)
    trace["latency"] = np.log1p(trace["latency"]/1e6)
    for name in TRACE.names:
        numeric_check(trace[name])
    ml = np.full((n, 2, len(METRICS)*2+1), np.nan)
    for (u, w, m), values in metrics.items():
        q1, mid, q3 = np.percentile(values, [25, 50, 75])
        ml[u, w, 2*m:2*m+2] = mid, q3-q1
    for (u, w), count in logs.items():
        ml[u, w, -1] = count
    numeric_check(ml)
    checks = dict(overlap_removed=dict(removed), outside=dict(outside), retained=dict(kept),
                  alias_terms_checked=aliases, metric_dictionary_size=len(METRICS),
                  numeric_cells_checked=ml.size + len(trace)*len(TRACE.names),
                  retained_free_text_fields=0, unsafe_fields=0, span_denominator=len(trace),
                  unmapped_emitters=kept["traces"]-len(trace), roster_size=n)
    return ml, trace, checks


def prepare(key_dir):
    configure()
    doc = json.loads(OUT.read_bytes())
    start = doc["start_epoch"]
    require(set(doc["cases"]) == set(TASKS), "missing case")
    receipts, keys = verify_source(key_dir)
    require(receipts == json.loads(DATA.read_bytes())["files"], "answer key integrity")
    taxonomy = json.loads((key_dir/"answer_key/taxonomy.json").read_bytes())
    windows, cuts = intervals(keys)
    require(CACHE.resolve() == CACHE, "redirected cache")
    CACHE.mkdir(exist_ok=True)
    for i, t in enumerate(TASKS):
        row = doc["cases"][t]
        if "redaction" in row:
            require(cache_hash(t) == row["cache_sha256"], "cache changed")
            continue
        guard(start)
        tick = time.perf_counter()
        ml, trace, row["redaction"] = read_case(t, windows[t], cuts[t], taxonomy)
        row["parse_and_aggregate_seconds"] = time.perf_counter()-tick
        guard(start, ml.nbytes + trace.nbytes + 16384)
        np.save(CACHE / (t+".ml.npy"), ml, allow_pickle=False)
        np.save(CACHE / (t+".trace.npy"), trace, allow_pickle=False)
        del ml, trace
        gc.collect()
        row["cache_sha256"] = cache_hash(t)
        doc["raw_cache_allocated_bytes"] = guard(start)
        doc["peak_rss_bytes"] = max(doc["peak_rss_bytes"], rss())
        doc["elapsed_s"] = time.time()-start
        OUT.write_text(json.dumps(doc, indent=2)+"\n")
        if i % 5 == 0 or i == len(TASKS)-1:
            print("redaction", i+1, doc["elapsed_s"], rss(), flush=True)


def cache_hash(task):
    require(task in TASKS, "off cohort")
    return sha(b"".join((CACHE/(task+"."+key+".npy")).read_bytes() for key in ("ml", "trace")))


def load_case(t, row):
    require(cache_hash(t) == row["cache_sha256"], "cache integrity")
    return tuple(np.load(CACHE/(t+"."+key+".npy"), allow_pickle=False) for key in ("ml", "trace"))


def measure_io():
    from scripts.audits.mm12_p1_phase_b_io import read_once, timed
    configure()
    doc = json.loads(OUT.read_bytes())
    require(all("redaction" in doc["cases"][t] for t in TASKS), "preparation incomplete")
    for index, t in enumerate(TASKS):
        row = doc["cases"][t]
        if "io_ns" in row:
            continue
        guard(doc["start_epoch"])
        # Remeasure the three original cases in this run. The three new ones
        # already have one complete timing series from this run.
        files = paths(t)
        tic = time.perf_counter()
        row["io_ns"] = timed(lambda: read_once(files))
        row["io_with_warmup_seconds"] = time.perf_counter()-tic
        gc.collect()
        doc["peak_rss_bytes"] = max(doc["peak_rss_bytes"], rss())
        doc["elapsed_s"] = time.time()-doc["start_epoch"]
        OUT.write_text(json.dumps(doc, indent=2)+"\n")
        print("warm io", index+1, round(doc["elapsed_s"], 2), flush=True)
