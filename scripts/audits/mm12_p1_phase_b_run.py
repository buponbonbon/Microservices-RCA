"""Locked Phase B runner. Run once after completing pinned ingestion and CPU I/O timing."""
import gc
import json
import math
import os
import platform
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pyarrow
import scipy
from threadpoolctl import threadpool_info

from scripts.audits.mm12_p1_preflight import DATA, verify_source, canonical
from scripts.audits.mm12_p1_phase_b_io import (
    CLOCK, DESIGN, OUT, TASKS, configure, guard, require, rss, sha, timed,
)
from scripts.audits.mm12_p1_phase_b_data import SEEDS, GROUP, load_case
from scripts.audits.mm12_p1_phase_b_features import (
    BRANCHES, M, MASK, CORE, NONROOT, CLEAN, aggregate, features, label, core_masks,
    summarize, nonroot, c1_masks, without_sources, check_inputs, mask_id,
)
from scripts.audits.mm12_p1_phase_b_model import fit, calibrate, predict

RESULTS = OUT.with_name("MM12_P1_RESULTS.json")
OOF = OUT.with_name("MM12_P1_OOF.json")
FOLD = {t: f["fold"] for f in DESIGN["folds"] for t in f["outer_test"]["task_ids"]}


def hardware():
    threads = {x["internal_api"]: x["num_threads"] for x in threadpool_info()}
    require(all(x["num_threads"] == 1 for x in threadpool_info()) and
            os.sched_getaffinity(0) == {0} and pyarrow.cpu_count() == 1, "thread configuration")
    return dict(cpu=next(l.split(":", 1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines()
                         if l.startswith("model name")), machine=platform.machine(), logical=os.cpu_count(),
                quota=Path("/sys/fs/cgroup/cpu.max").read_text().strip(), affinity=[0], threads=threads,
                python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                pyarrow=pyarrow.__version__, arrow_threads=pyarrow.cpu_count(), seeds=SEEDS)


def profile(ns):
    if not ns:
        return None
    data = sorted(ns)
    return dict(n=len(data), cases_per_s=len(data)*1e9/sum(data),
                **{f"p{p}_ms": data[math.ceil(p*len(data)/100)-1]/1e6 for p in (50, 95, 99)})


def calibrate_all(samples, keys, start):
    models, thresholds, audit = {}, {}, []
    for fold in DESIGN["folds"]:
        dev = fold["inner_dev"]["task_ids"]
        cal = fold["inner_cal"]["task_ids"]
        y = {t: label(t, keys) for t in dev+cal}
        for seed in SEEDS:
            for branch in BRANCHES:
                guard(start)
                ref = fold["fold"], seed, branch
                views = (CLEAN,) if branch in (M, MASK) else CORE
                model = fit([(features(samples[t, seed, s], branch)[0], y[t])
                             for t in dev for s in views])
                models[ref] = model
                values = {}
                for s in CORE:
                    threshold = calibrate(model, [(features(samples[t, seed, s], branch),
                                                   y[t], GROUP[t]) for t in cal])
                    thresholds[ref, s] = threshold
                    values[s] = threshold
                audit.append(dict(fold=ref[0], seed=seed, branch=branch, iterations=model.iterations,
                                  kept_dimensions=len(model.beta), thresholds=values))
        print("locked fold", fold["fold"], round(time.time()-start, 1), flush=True)
    return models, thresholds, audit


class Evaluator:
    def __init__(self, doc, keys):
        self.doc = doc
        self.keys = keys
        self.start = doc["start_epoch"]
        self.profile = defaultdict(list)
        self.times = defaultdict(list)
        self.pending = {}
        self.masks = {}
        self.severity = {}
        self.samples = {}

    def register(self, t, seed, s, z, deleted, obj, empty_reason=None):
        key = t, seed, s
        require(key not in self.masks, "duplicate mask")
        count = int(deleted.sum())
        self.masks[key] = (mask_id(z, deleted), count,
                           None if count else (empty_reason or "NO_SPANS"))
        tic = CLOCK()
        prepared = aggregate(obj)
        self.times["contrast_aggregation"].append(CLOCK()-tic)
        check_inputs(prepared)
        return prepared

    def core(self):
        for t in TASKS:
            guard(self.start)
            ml, z = load_case(t, self.doc["cases"][t])
            tic = CLOCK()
            clean = summarize(ml, z)
            self.times["source_aggregation"].append(CLOCK()-tic)
            for seed in SEEDS:
                for s, mask in core_masks(t, seed, self.keys, clean).items():
                    deleted = mask[z["u"], z["w"]]
                    self.samples[t, seed, s] = self.register(
                        t, seed, s, z, deleted, without_sources(clean, mask))
            del z, ml
            gc.collect()
        self.models, self.thresholds, self.audit = calibrate_all(self.samples, self.keys, self.start)
        self.lock = sha(canonical(self.audit))

    def score(self, t, seed, s, prepared):
        for branch in BRANCHES:
            ref = (FOLD[t], seed, branch)
            model = self.models[ref]
            threshold = self.thresholds[ref, s if s in CORE else CLEAN]
            inputs = features(prepared, branch)
            key = t, seed, s, branch
            require(key not in self.pending, "duplicate prediction")
            self.profile["feature", branch, s, seed].extend(timed(lambda: features(prepared, branch)))
            self.profile["ranking", branch, s, seed].extend(timed(lambda: predict(model, inputs, threshold)))
            self.pending[key] = predict(model, inputs, threshold)

    def outer(self):
        for i, t in enumerate(TASKS):
            guard(self.start)
            ml, z = load_case(t, self.doc["cases"][t])
            clean = summarize(ml, z)
            for seed in SEEDS:
                for s in CORE:
                    self.score(t, seed, s, self.samples[t, seed, s])
                mask, why = nonroot(t, seed, self.keys, clean)
                x = self.register(t, seed, NONROOT, z, mask[z["u"], z["w"]],
                                  without_sources(clean, mask), why)
                self.score(t, seed, NONROOT, x)
                for pair, receipt, random, structured in c1_masks(t, seed, z, len(ml)):
                    self.severity[t, seed, pair] = receipt
                    for side, deleted in (("random", random), ("structured", structured)):
                        name = "C1/"+pair+"/"+side
                        tic = CLOCK()
                        agg = summarize(ml, z[~deleted])
                        self.times["c1_aggregation"].append(CLOCK()-tic)
                        self.score(t, seed, name, self.register(t, seed, name, z, deleted, agg))
            del z, ml
            gc.collect()
            if i % 5 == 0 or i == len(TASKS)-1:
                print("OOF", i+1, round(time.time()-self.start, 2), rss(), flush=True)

    def freeze(self):
        require(len(self.pending) == 77*3*11*6 and len(self.masks) == 77*3*11, "incomplete OOF")
        require(sha(canonical(self.audit)) == self.lock, "calibration changed")
        frozen = tuple(sorted(self.pending.items()))
        # Only now join held-out correctness. Never export names, features or root codes.
        actual = {t: label(t, self.keys) for t in TASKS}
        rows = {}
        for (t, seed, s, branch), (v, p, evidence, reason) in frozen:
            rows[t, seed, s, branch] = (reason, p, evidence, v, None if v is None else v == actual[t])
        return rows

    def latency(self):
        timings = dict(io_decode=profile([v for t in TASKS for v in self.doc["cases"][t]["io_ns"]]),
                       parse_and_aggregate=profile([r["parse_and_aggregate_seconds"]*1e9
                                                    for r in self.doc["cases"].values()]))
        timings.update({k: profile(v) for k, v in self.times.items()})
        details = []
        for phase in ("feature", "ranking"):
            timings[phase] = profile([v for k, ns in self.profile.items() if k[0] == phase for v in ns])
        for (phase, branch, s, seed), ns in self.profile.items():
            details.append(dict(phase=phase, branch=branch, scenario=s, seed=seed, **profile(ns)))
        return dict(overall=timings, detail=details, warmup=5, repeats=30,
                    repeated_phases=["io_decode", "feature", "ranking"])


def public_decision(row):
    # A correct RANK identifies the answer if the local code is also published.
    # Keep the selected index private after the paired correctness join.
    reason, p, score, v, correct = row
    return ["ABSTAIN" if v is None else "RANK", None if v is not None else reason, p, score, correct]


def run(key_dir):
    from scripts.audits.mm12_p1_phase_b_stats import report
    configure()
    machine = hardware()
    doc = json.loads(OUT.read_bytes())
    guard(doc["start_epoch"])
    require(set(doc["cases"]) == set(TASKS) and
            all(len(r["io_ns"]) == 30 for r in doc["cases"].values()), "I/O incomplete")
    receipts, keys = verify_source(key_dir)
    require(receipts == json.loads(DATA.read_bytes())["files"], "key integrity")
    evaluation = Evaluator(doc, keys)
    evaluation.core()
    evaluation.outer()
    rows = evaluation.freeze()
    guard(evaluation.start, 20_000_000)
    payload = dict(branches=BRANCHES, columns=["task_id", "seed", "scenario", "mask_sha256",
                   "n_deleted", "empty_reason", "branch_predictions_in_order"],
                   prediction_columns=["action", "reason", "p_top", "evidence_coverage_score", "rank_correct"],
                   rows=[[t, seed, s, *mask, [public_decision(rows[t, seed, s, b]) for b in BRANCHES]]
                         for (t, seed, s), mask in sorted(evaluation.masks.items())],
                   c1=[dict(task_id=t, seed=seed, pair=pair, **r)
                       for (t, seed, pair), r in sorted(evaluation.severity.items())])
    OOF.write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False)+"\n")
    results = report(rows, evaluation.severity, keys, doc)
    results.update(hardware=machine, timing=evaluation.latency(), thresholds=evaluation.audit,
                   calibration_sha256=evaluation.lock, oof_sha256=sha(OOF.read_bytes()),
                   manifest_sha256=sha(OUT.read_bytes()),
                   empty_masks=dict(Counter(s for (_, seed, s), m in evaluation.masks.items() if m[1] == 0)))
    results["resources"]["peak_rss_bytes"] = max(rss(), doc["peak_rss_bytes"])
    results["resources"]["data_and_cache_bytes"] = guard(evaluation.start, 10_000_000)
    results["resources"]["elapsed_through_statistics_s"] = time.time()-evaluation.start
    RESULTS.write_text(json.dumps(results, indent=2, allow_nan=False)+"\n")
    print(results["gate_p1"], results["resources"], flush=True)
