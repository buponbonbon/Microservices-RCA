"""Isolated interventions and numeric sufficient statistics. Only the evaluator reads labels."""
import hashlib
import json
from dataclasses import dataclass

import numpy as np

from scripts.audits.mm12_p1_phase_b_data import numeric_check
from scripts.audits.mm12_p1_phase_b_io import paths, require, sha
from scripts.audits.mm12_p1_phase_b_smoke import resolve
from scripts.audits.mm12_p1_preflight import oracle

CLEAN, TARGET, CALLER, RANDOM, PRE, ALERT = CORE = (
    "clean", "target-trace-drop", "caller-trace-drop", "random-50%-trace-drop",
    "pre-only-drop", "alert-window-only-drop")
NONROOT = "non-root-trace-drop"
PAIRS = ("correlated-service/caller-drop", "alert-window-only-drop")
M, RAWMASK, CONCAT, BW, SIB, MASK = BRANCHES = (
    "M-only", "CONCAT-raw-mask + aug", "CONCAT-observed-only + aug",
    "BW-ABSTAIN v2", "BW-ABSTAIN v2 + sibling", "Mask-only")
PRIMARY = (BW, CONCAT)


@dataclass
class Summary:
    ml: np.ndarray
    trace: np.ndarray
    mapped: np.ndarray
    edge: np.ndarray


def summarize(ml, z):
    """Group remaining spans by emitter, phase and resolved edge."""
    n = len(ml)
    trace = np.full((n, 2, 3), np.nan)
    edge = np.full((n, n, 2, 2), np.nan)
    mapped = np.zeros((n, n, 2), bool)
    for w in (0, 1):
        phase = z[z["w"] == w]
        for u in np.unique(phase["u"]):
            block = phase[phase["u"] == u]
            latency = block["latency"]
            latency = latency[np.isfinite(latency)]
            err = block["error"]
            err = err[err >= 0]
            trace[u, w, 0] = len(block)
            if len(latency):
                trace[u, w, 1] = np.median(latency)
            if len(err):
                trace[u, w, 2] = err.mean()
            for v in np.unique(block["v"]):
                if v < 0:
                    continue
                mapped[u, v, w] = True
                rows = block[(block["v"] == v) & (block["error"] >= 0)]
                if len(rows):
                    edge[u, v, w] = rows["error"].mean(), np.median(rows["latency"])
    return Summary(ml, trace, mapped, edge)


def without_sources(s, remove):
    # Every core intervention removes whole source/window blocks. Filtering the
    # independent blocks before cross-service contrasts is exact.
    trace, edge, mapped = s.trace.copy(), s.edge.copy(), s.mapped.copy()
    trace[remove] = np.nan
    edge.transpose(0, 2, 1, 3)[remove] = np.nan
    mapped.transpose(0, 2, 1)[remove] = False
    return Summary(s.ml, trace, mapped, edge)


def contrasts(s):
    n = len(s.ml)
    score = np.full(n, np.nan)
    witness = np.full((n, 4), np.nan)
    mapped = s.mapped.any(axis=2).sum(axis=0)
    diffs = s.edge[:, :, 1] - s.edge[:, :, 0]
    valid = np.isfinite(diffs).all(axis=2)
    for v in np.flatnonzero(valid.any(axis=0)):
        callers = np.flatnonzero(valid[:, v])
        score[v] = len(callers)/mapped[v]
        witness[v, :2] = np.median(diffs[callers, v], axis=0)
        sibling = []
        for u in callers:
            other = valid[u].copy()
            other[v] = False
            if other.any():
                sibling.append(diffs[u, v] - np.median(diffs[u, other], axis=0))
        if sibling:
            witness[v, 2:] = np.median(sibling, axis=0)
    return score, witness


@dataclass
class Prepared:
    ml: np.ndarray
    trace: np.ndarray
    score: np.ndarray
    witness: np.ndarray


def aggregate(s):
    score, witness = contrasts(s)
    return Prepared(s.ml, s.trace, score, witness)


def features(s, branch):
    """Build only the requested numeric view from in-memory aggregates."""
    n = len(s.ml)
    if branch == M:
        return s.ml[:, :, :-1].reshape(n, -1), s.score
    if branch in (RAWMASK, MASK):
        bits = np.column_stack((np.isfinite(s.ml[:, :, :-1]).any(2),
                                np.isfinite(s.ml[:, :, -1]), np.isfinite(s.trace[:, :, 0]))).astype(float)
        if branch == MASK:
            return bits, s.score
    parts = [s.ml.reshape(n, -1), s.trace.reshape(n, -1)]
    score = s.score
    if branch == RAWMASK:
        parts.append(bits)
    elif branch == BW:
        parts.append(s.witness[:, :2])
    elif branch == SIB:
        parts.append(s.witness)
        score = np.where(np.isfinite(s.witness[:, 2]), s.score, np.nan)
    elif branch != CONCAT:
        raise ValueError("unknown branch")
    return np.column_stack(parts), score


def check_inputs(s):
    for branch in BRANCHES:
        x, score = features(s, branch)
        numeric_check(x)
        numeric_check(score)
        require(len(x) == len(score) and np.all((score[np.isfinite(score)] > 0) &
                                                (score[np.isfinite(score)] <= 1)), "bad coverage")


def matched(n, d):
    return n > 0 and 35*n <= 100*d <= 45*n


def severity(n, d):
    r = d/n if n else None
    ok = matched(n, d)
    return dict(N_span=n, random_deleted=d, structured_deleted=d, random_rate=r,
                structured_rate=r, status="MATCHED" if ok else "UNMATCHED_SEVERITY",
                reason=None if ok else ("EMPTY" if not n else "OUTSIDE_TOLERANCE"))


def evaluator_roster(t):
    topology = json.loads(paths(t)["topology.json"].read_bytes())
    return resolve(t, topology)[0]


def label(t, keys):
    level, pair = oracle(keys[t])
    require(level == "service", "invalid oracle")
    return evaluator_roster(t)[pair[1]]


def service_order(t, seed, codes):
    return [codes[v] for v in sorted(codes, key=lambda v: (sha(f"{seed}/{t}/{v}".encode()), v))]


def core_masks(t, seed, keys, clean):
    codes = evaluator_roster(t)
    root = codes[oracle(keys[t])[1][1]]
    order = service_order(t, seed, codes)
    masks = {name: np.zeros((len(codes), 2), dtype=bool) for name in CORE}
    masks[TARGET][root] = True
    masks[CALLER][clean.mapped[:, root].any(axis=1)] = True
    masks[RANDOM][order[:len(order)//2]] = True
    masks[PRE][root, 0] = True
    masks[ALERT][root, 1] = True
    return masks


def nonroot(t, seed, keys, clean):
    codes = evaluator_roster(t)
    root = codes[oracle(keys[t])[1][1]]
    pool = [i for i in service_order(t, seed, codes) if i != root]
    remove = np.zeros((len(codes), 2), dtype=bool)
    if not pool:
        return remove, "NO_CANDIDATE"
    remove[pool[0]] = True
    return remove, None if np.isfinite(clean.trace[pool[0], :, 0]).any() else "NO_SPANS"


def mask_id(z, deleted):
    return sha(z["row"][deleted].tobytes())


def c1_masks(t, seed, z, n_services):
    """Generate both matched arms over exactly the same sorted original row IDs."""
    n = len(z)
    k = (4*n+5)//10
    prefix = f"{seed}/{t}/".encode()
    hashes = np.fromiter((hashlib.sha256(prefix + str(i).encode()).digest()
                          for i in z["row"].tolist()), dtype="V32", count=n)
    order = hashes.argsort(kind="stable")
    alert = order[z["w"][order] == 1]
    services = service_order(t, seed, evaluator_roster(t))
    require(len(services) == n_services, "roster mismatch")
    counts = np.bincount(z["u"], minlength=n_services)
    cumulative = np.r_[0, np.cumsum(counts[services])]
    blocks = int(np.argmin(np.abs(cumulative-k)))
    correlated = np.isin(z["u"], services[:blocks])
    window = np.zeros(n, dtype=bool)
    window[alert[:k]] = True
    for name, structured in zip(PAIRS, (correlated, window)):
        d = int(structured.sum())
        random = np.zeros(n, dtype=bool)
        random[order[:d]] = True
        require(int(random.sum()) == d, "unpaired severity")
        yield name, severity(n, d), random, structured
