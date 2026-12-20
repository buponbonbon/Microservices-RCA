"""Resource-only smoke. No labels, model fitting, scoring or gate selection."""
import gc
import json
import math
import time
from collections import Counter, defaultdict
from datetime import datetime
from statistics import mean
from urllib.parse import urlsplit

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

from scripts.audits.mm12_p1_phase_b_io import (
    BUDGET, CLOCK, COLUMNS, OUT, SCREEN, SMOKE, STOP_BYTES, TASKS, batches, configure,
    guard, paths, read_once, require, rss, sha, timed,
)

# A fixed numeric projection for technical timing only. No learned vocabulary.
METRICS = {k: i for i, k in enumerate((
    "slow_count", "error_count", "request_count", "avg_request_latency_seconds",
    "deployment_desired_replicas", "deployment_available_replicas", "deployment_ready_replicas",
    "deployment_availability_rate", "deployment_memory_usage_total", "deployment_cpu_usage_total",
    "deployment_cpu_usage_vs_limits", "deployment_cpu_usage_vs_requests", "error_rate",
))}


def resolve(task, topology):
    entities = topology["entities"]
    names = {e["id"]: e["name"] for e in entities if e["type"] == "apm.service"}
    ordered = sorted(names.values(), key=lambda v: sha(f"{task}/{v}".encode()))
    require(len(set(ordered)) == len(ordered) > 0, "ambiguous roster")
    codes = {name: i for i, name in enumerate(ordered)}
    hosts = Counter(e["name"] for e in entities if e["type"] == "k8s.service"
                    and e["props"].get("namespace") == "cms-demo")
    peers = {s: i for s, i in codes.items() if hosts[s] == 1}
    owners = defaultdict(set)
    for sid, name in names.items():
        owners[sid].add(codes[name])
    for edge in topology["edges"]:
        if edge["src"] in names and edge["relation"] in {"contains", "deployed_as"}:
            owners[edge["dst"]].update(owners[edge["src"]])
    for edge in topology["edges"]:
        if edge["relation"] == "hosts" and edge["src_type"] == "k8s.pod":
            owners[edge["src"]].update(owners[edge["dst"]])
        if edge["relation"] == "manages" and edge["dst_type"] == "k8s.pod":
            owners[edge["dst"]].update(owners[edge["src"]])
    unique = {k: next(iter(v)) for k, v in owners.items() if len(v) == 1}
    pods = {x["name"]: unique[x["id"]] for x in entities
            if x["type"] == "k8s.pod" and x["id"] in unique}
    return codes, peers, unique, pods


def peer(attrs, peers):
    if attrs.get("call.kind") not in ("http_client", "rpc_client"):
        return None
    found = set()
    for k in ("server.address", "net.peer.name", "http.host", "peer.service",
              "upstream_cluster", "upstream_cluster.name", "http.url", "url.full"):
        value = attrs.get(k)
        if value:
            host = urlsplit(value).hostname if "://" in value else value.split(":")[0]
            if host not in peers:
                return None
            found.add(peers[host])
    return next(iter(found)) if len(found) == 1 else None


def outcome(a, code):
    grpc = str(a.get("rpc.grpc.status_code"))
    if grpc.isdigit() and int(grpc) <= 16:
        return int(grpc) != 0
    for k in ("http.status_code", "http.response.status_code"):
        value = str(a.get(k))
        if value.isdigit() and 100 <= int(value) < 600:
            return int(value) >= 400
    return code == "2" if code in ("1", "2") else None


def stamp(text):
    dt = datetime.fromisoformat(text)
    require(dt.tzinfo is not None, "timezone missing")
    return int(dt.timestamp()) * 10**9 + dt.microsecond * 1000


def numeric_extract(task):
    """Exercise both windows on the smoke samples only. Discard numeric aggregates."""
    files = paths(task)
    contract = json.loads(files["task.json"].read_bytes())
    require(contract["task_version"] == "v1.1" and contract["task_id"] == task, "wrong task")
    a, b = (stamp(contract["alert_window"][k]) for k in ("start", "end"))
    require(b > a, "bad window")
    left = 2 * a - b
    codes, peers, entities, pods = resolve(task, json.loads(files["topology.json"].read_bytes()))
    processed = Counter()
    metrics, durations, edges = (defaultdict(list) for _ in range(3))
    log_counts = Counter()
    for key, batch in batches(files):
        processed[key] += batch.num_rows
        if key == "logs":
            # Arrow normalizes ISO8601 offsets and preserves ns.
            ticks = pc.cast(pc.cast(batch.column(0), pa.timestamp("ns", tz="UTC")), "int64").to_numpy()
        elif key == "metrics":
            ticks = batch.column(0).to_numpy() * 1000
        else:
            ticks = pc.cast(batch.column(0), "int64").to_numpy()
        indices = np.flatnonzero((ticks >= left) & (ticks < b))
        if not len(indices):
            continue
        part = batch.take(indices)
        phases = (ticks[indices] >= a).astype(int).tolist()
        if key == "metrics":
            for w, eid, metric, value in zip(phases, *(c.to_pylist() for c in part.columns[1:])):
                if eid in entities and metric in METRICS and value is not None and math.isfinite(value):
                    metrics[w, entities[eid], METRICS[metric]].append(value)
        elif key == "logs":
            for w, pod in zip(phases, part.column(1).to_pylist()):
                if pod in pods:
                    log_counts[w, pods[pod]] += 1
        else:
            for w, start, end, kind, dur, status, name, text in zip(
                    phases, ticks[indices].tolist(), *(c.to_pylist() for c in part.columns[1:])):
                if name not in codes or not str(dur).isdigit() or int(end) - start != int(dur):
                    continue
                u = codes[name]
                latency = math.log1p(int(dur) / 1e6)
                durations[w, u].append(latency)
                if kind == "3":
                    attrs = json.loads(text or "{}")
                    v = peer(attrs, peers)
                    error = outcome(attrs, status)
                    if v is not None and v != u and error is not None:
                        edges[w, u, v].append((latency, int(error)))
    for mapping in (metrics, durations, edges, log_counts):
        for index, values in mapping.items():
            require(all(type(i) is int for i in index) and np.asarray(values).dtype.kind in "fi",
                    "non-numeric projection")
    for values in metrics.values():
        np.percentile(values, [25, 50, 75])
    for values in durations.values():
        np.median(values)
    for values in edges.values():
        array = np.asarray(values)
        np.median(array[:, 0])
        array[:, 1].mean()
    return dict(scanned=dict(processed), numeric_groups_checked=sum(map(len, (
        metrics, durations, edges, log_counts))), free_text_fields_retained=0, nonnumeric_groups=0)


def forecast(cases):
    """Sequential one-worker projection. Separate measured components and Phase A allowances."""
    require(set(cases) == set(SMOKE), "incomplete smoke sample")
    measured = list(cases.values())
    inv = SCREEN["inventory"]
    ratio = inv["raw_telemetry_bytes"] / sum(inv["task_bytes"][t] for t in SMOKE)
    times = {key: sum(r[key] for r in measured) * ratio
             for key in ("acquisition_s", "integrity_s", "extraction_s")}
    # Extraction already decodes once. Charge only the other 34 passes.
    times["additional_warm_io_s"] = 34 * sum(mean(r["io_ns"]) for r in measured) * ratio / 1e9
    times["model_and_aggregation_s"] = SCREEN["forecast"]["model_and_aggregation_seconds"]
    times["other_s"] = SCREEN["forecast"]["other_seconds"]
    wall = sum(times.values())
    peak = max(r[k] for r in measured for k in ("peak_rss_bytes", "io_peak_rss_bytes", "extract_peak_rss_bytes"))
    disk = inv["planned_disk_bytes"]
    return {"sample_to_population_bytes_ratio": ratio, "projected_components_s": times,
            "wall_seconds": wall, "wall_limit_s": BUDGET, "observed_peak_rss_bytes": peak,
            "projected_single_case_rss_bytes": peak, "planned_disk_bytes": disk,
            "pass": wall <= BUDGET and peak <= 4_000_000_000 and disk < STOP_BYTES}


def complete_smoke():
    configure()
    doc = json.loads(OUT.read_bytes())
    for task in SMOKE:
        guard(doc["start_epoch"])
        row = doc["cases"][task]
        files = paths(task)
        if "io_ns" not in row:
            row["io_ns"] = timed(lambda: read_once(files))
            row["io_peak_rss_bytes"] = rss()
        start = CLOCK()
        row["projection_check"] = numeric_extract(task)
        row["extraction_s"] = (CLOCK() - start) / 1e9
        row["extract_peak_rss_bytes"] = rss()
        require(all(row["projection_check"]["scanned"][k] == row["files"][k + ".parquet"]["rows"]
                    for k in COLUMNS), "incomplete scan")
        print(task, row["extraction_s"], rss(), flush=True)
        gc.collect()
    doc["smoke"] = forecast(doc["cases"])
    doc["elapsed_s"] = time.time() - doc["start_epoch"]
    doc["raw_allocated_bytes"] = guard(doc["start_epoch"])
    OUT.write_text(json.dumps(doc, indent=2) + "\n")
    print(doc["smoke"])


if __name__ == "__main__":
    complete_smoke()
