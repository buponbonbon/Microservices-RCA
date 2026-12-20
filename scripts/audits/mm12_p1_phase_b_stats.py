"""Paired exploratory inference with one prediction per task per seed and mask."""
import json
from collections import Counter

import numpy as np

from scripts.audits.mm12_p1_phase_b_io import DESIGN, TASKS, require, sha
from scripts.audits.mm12_p1_phase_b_data import GROUP, SEEDS
from scripts.audits.mm12_p1_phase_b_retry import RETRY
from scripts.audits.mm12_p1_phase_b_features import (
    BRANCHES, PRIMARY, BW, CONCAT, M, CORE, TARGET, RANDOM, CALLER, NONROOT, PAIRS,
)
from scripts.audits.mm12_p1_preflight import oracle


def enough(n, k):
    return n > 0 and 10*(k-1) >= n


def avg(xs):
    return float(np.mean(xs)) if xs and None not in xs else None


def curve(errors):
    risk = np.cumsum(errors)/np.arange(1, len(errors)+1)
    return dict(risk=risk.tolist(), aurc=float(((risk[1:]+risk[:-1])/2).mean()),
                selective_ac_at_cmax=float(1-risk[-1]))


def ordered(rows, ids, s, b, seed):
    return sorted((t for t in ids if rows[t, seed, s, b][0] == "RANK"),
                  key=lambda t: (-rows[t, seed, s, b][1], sha(t.encode())))


def shared(rows, ids, scenarios):
    return min(len(ordered(rows, ids, s, b, seed)) for s in scenarios for b in PRIMARY for seed in SEEDS)


def scenario(rows, ids, s, k=None, branches=BRANCHES):
    n = len(ids)
    if k is None:
        k = shared(rows, ids, [s])
    usable = enough(n, k)
    result = dict(n=n, k=k, common=[1/n, k/n] if k else None, sufficient=usable, branches={})
    accepted = {}
    for b in branches:
        by_seed = []
        for seed in SEEDS:
            rank = ordered(rows, ids, s, b, seed)
            accepted[b, seed] = set(rank)
            correct = [rows[t, seed, s, b][4] for t in rank]
            reasons = Counter(rows[t, seed, s, b][0] for t in ids)
            item = dict(seed=seed, counts=dict(reasons), accepted=len(rank), correct=sum(correct),
                        coverage=len(rank)/n if n else None,
                        correct_per_case=sum(correct)/n if n else None,
                        aurc=None, selective_ac_at_cmax=None, risk=None)
            if usable and len(rank) >= k:
                item.update(curve([not ok for ok in correct[:k]]))
            by_seed.append(item)
        result["branches"][b] = dict(by_seed=by_seed, **{
            name: avg([r[name] for r in by_seed]) for name in
            ("coverage", "correct_per_case", "aurc", "selective_ac_at_cmax")})
    result["intersection_by_seed"] = [len(accepted[BW, seed] & accepted[CONCAT, seed]) for seed in SEEDS]
    left, right = (result["branches"][b] for b in PRIMARY)
    result["D"] = right["aurc"]-left["aurc"] if usable else None
    result["paired_ac_delta"] = avg([a["selective_ac_at_cmax"]-c["selective_ac_at_cmax"]
                                     for a, c in zip(left["by_seed"], right["by_seed"])]) if usable else None
    return result


def bootstrap(rows):
    groups = sorted(DESIGN["groups"])
    require(len(groups) == 24, "group count")
    draws = np.random.Generator(np.random.PCG64(42)).integers(0, 24, size=(10000, 24))
    multiplicity = np.zeros((10000, 24), int)
    np.add.at(multiplicity, (np.arange(10000)[:, None], draws), 1)
    # A group weight applies to the entire record, never individually to seeds,
    # masks or branches. Only target D participates in this interval.
    sizes = multiplicity @ np.array([len(DESIGN["groups"][g]) for g in groups])
    orders = {}
    k = sizes.copy()
    for b in PRIMARY:
        for seed in SEEDS:
            order = ordered(rows, TASKS, TARGET, b, seed)
            columns = [groups.index(GROUP[t]) for t in order]
            errors = np.array([not rows[t, seed, TARGET, b][4] for t in order])
            orders[b, seed] = columns, errors
            k = np.minimum(k, multiplicity[:, columns].sum(axis=1))
    invalid = int((10*(k-1) < sizes).sum())
    receipt = dict(seed=42, generator="PCG64", draws=10000, groups=24, invalid=invalid, ci95_D=None)
    if invalid:
        return receipt
    samples = []
    for weights, width in zip(multiplicity, k):
        d = 0.
        for (b, seed), (columns, errors) in orders.items():
            loss = np.repeat(errors, weights[columns])[:width]
            d += (1 if b == CONCAT else -1)*curve(loss)["aurc"]/3
        samples.append(d)
    receipt["ci95_D"] = np.percentile(samples, [2.5, 97.5], method="linear").tolist()
    return receipt


def gate(valid, gain, reversals, beats_m, ci, p0, unseen):
    if not valid:
        return "HOLD_P1_COVERAGE"
    if gain < .1 or min(reversals) < -.03 or not beats_m:
        return "NO_GO_ALGO_PIVOT_EMPIRICAL"
    if ci is None or ci[0] <= 0 or p0 is None or unseen is None or p0*unseen < 0:
        return "HOLD_P1_UNCERTAIN"
    return "EXPLORATORY_PASS_REVIEW_FOR_P2"


def matched_report(rows, severity, ids, pair):
    failures = [{t for t in ids if severity[t, seed, pair]["status"] != "MATCHED"} for seed in SEEDS]
    bad = set.union(*failures)
    ok = sorted(set(ids) - bad)
    arms = ["C1/"+pair+"/"+arm for arm in ("random", "structured")]
    k = shared(rows, ok, arms)
    return dict(unmatched_by_seed=[len(f) for f in failures], unmatched_unique=len(bad),
                matched_all_seeds=len(ok), k=k, sufficient=enough(len(ok), k),
                arms={s: scenario(rows, ok, s, k, PRIMARY) for s in arms})


def report(rows, severity, keys, doc):
    p0 = set(DESIGN["p0_task_ids"])
    fresh = {t for g in DESIGN["groups"].values() if p0.isdisjoint(g) for t in g}
    sets = {"all": TASKS, "p0": sorted(p0), "unseen": sorted(set(TASKS)-p0),
            "unexposed": sorted(fresh)}
    require(list(map(len, sets.values())) == [77, 18, 59, 11], "cohort")
    result = {}
    for name, ids in sets.items():
        roots = Counter(oracle(keys[t])[1][1] for t in ids)
        result[name] = dict(n=len(ids), groups=len({GROUP[t] for t in ids}),
                            majority_class_rate=max(roots.values())/len(ids),
                            mean_inverse_roster=avg([1/doc["cases"][t]["redaction"]["roster_size"] for t in ids]),
                            scenarios={s: scenario(rows, ids, s) for s in CORE+(NONROOT,)},
                            c1={p: matched_report(rows, severity, ids, p) for p in PAIRS})
    scenarios = result["all"]["scenarios"]
    target = scenarios[TARGET]
    k = min(scenarios[s]["k"] for s in (TARGET, RANDOM, CALLER))
    comparator = target["branches"][CONCAT]["aurc"]
    gain = target["D"]/comparator if comparator else (0 if comparator == 0 else None)
    reversals = [scenarios[s]["paired_ac_delta"] for s in (RANDOM, CALLER)]
    beats = target["branches"][BW]["correct_per_case"] > target["branches"][M]["correct_per_case"]
    ci = bootstrap(rows)
    status = gate(enough(77, k), gain, reversals, beats, ci["ci95_D"],
                  *(result[s]["scenarios"][TARGET]["D"] for s in ("p0", "unseen")))
    retry = json.loads(RETRY.read_bytes())
    counts = Counter(f["verified_by"] for r in doc["cases"].values() for f in r["files"].values())
    require(sum(counts.values()) == 539, "file count")
    codes = Counter(retry["http_cumulative"])+Counter(doc["batches"][-1]["http_cumulative"])
    checks = [r["redaction"] for r in doc["cases"].values()]
    return dict(gate_p1=status, reporting="INCONCLUSIVE_LIMITED_EVIDENCE" if status.startswith("HOLD_") else status,
                independent_confirmation="HOLD_SAMPLE", cohorts=result, gate_k=k, gain=gain,
                reversals=reversals, beats_m=beats, bootstrap=ci,
                source_verification=dict(counts, SOURCE_DIGEST_UNAVAILABLE=0, corrupt=0, lfs_unresolved=0),
                redaction=dict(overlap_removed={m:sum(c["overlap_removed"][m] for c in checks)
                                               for m in ("metrics", "logs", "traces")},
                               **{k:sum(c[k] for c in checks) for k in
                                  ("numeric_cells_checked", "unsafe_fields", "retained_free_text_fields")}),
                resources=dict(retry_projection=retry["projection"], http=dict(codes),
                               raw_allocated_bytes=doc["raw_allocated_bytes"],
                               downloaded_bytes=retry["downloaded_bytes"]+sum(b["downloaded_bytes"] for b in doc["batches"]),
                               network_download_seconds=retry["network_download_seconds"]+sum(
                                   b["network_download_seconds"] for b in doc["batches"]),
                               integrity_seconds=sum(r["integrity_seconds"] for r in doc["cases"].values()),
                               local_parse_and_redact_seconds=sum(r["parse_and_aggregate_seconds"]
                                                                 for r in doc["cases"].values()),
                               warm_file_decode_seconds=sum(r["io_with_warmup_seconds"] for r in doc["cases"].values())))
