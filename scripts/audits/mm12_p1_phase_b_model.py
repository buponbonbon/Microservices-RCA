"""V2.1 linear conditional softmax, empirical selective calibration and locked decisions."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction

import numpy as np
from scipy.optimize import minimize

from scripts.audits.mm12_p1_phase_b_io import require


@dataclass
class Model:
    use: np.ndarray
    center: np.ndarray
    scale: np.ndarray
    beta: np.ndarray
    iterations: int

    def probabilities(self, x):
        # Missing coordinates contribute no term to the logit.
        observed = x[:, self.use]
        z = (observed - self.center) / self.scale
        logits = np.where(np.isfinite(observed), z, 0.) @ self.beta
        exp = np.exp(logits - logits.max())
        return exp / exp.sum()


def fit(examples):
    """Equal task weights. Each task has one clean loss or exactly six losses."""
    x = np.concatenate([row for row, _ in examples])
    valid = np.isfinite(x)
    counts = valid.sum(0)
    center = np.nansum(x, axis=0)/np.maximum(counts, 1)
    spread = np.sqrt(np.nansum((x-center)**2, axis=0)/np.maximum(counts, 1))
    use = (counts > 0) & (np.nanmax(x, axis=0, initial=-np.inf) >
                          np.nanmin(x, axis=0, initial=np.inf)) & (spread > 0)
    model = Model(use, center[use], spread[use], np.zeros(int(use.sum())), 0)
    if not use.any():
        return model
    z = (x[:, use]-model.center)/model.scale
    design = np.ascontiguousarray(np.where(valid[:, use], z, 0.))
    sizes = np.array([len(row) for row, _ in examples])
    starts = sizes.cumsum()-sizes
    roots = starts + np.array([y for _, y in examples])
    def objective(beta):
        logits = design @ beta
        centered = logits - np.repeat(np.maximum.reduceat(logits, starts), sizes)
        exp = np.exp(centered)
        sums = np.add.reduceat(exp, starts)
        loss = (np.log(sums)-centered[roots]).mean() + .01 * (beta @ beta)
        slope = exp / np.repeat(sums, sizes)
        slope[roots] -= 1
        return loss, (design.T @ slope)/len(starts) + .02*beta
    solution = minimize(objective, model.beta, method="L-BFGS-B", jac=True, options={"maxiter": 200})
    require(solution.success and np.isfinite(solution.x).all(), "optimization failed")
    model.beta = solution.x
    model.iterations = int(solution.nit)
    return model


def quantile(rows, level):
    counts = Counter(g for _, g in rows)
    mass = Fraction()
    for value, group in sorted(rows):
        mass += Fraction(1, len(counts)*counts[group])
        if mass >= level:
            return float(value)
    raise ValueError("empty calibration set")


def calibrate(model, examples):
    losses, probs, scores = [], [], []
    for (x, score), y, group in examples:
        p = model.probabilities(x)
        valid = len(p) > 0 and np.isfinite(p).all()
        losses.append((1-p[y] if valid else np.inf, group))
        if valid:
            v = int(p.argmax())
            if (p == p[v]).sum() == 1 and np.isfinite(score[v]):
                probs.append((p[v], group))
                scores.append((score[v], group))
    q = quantile(losses, Fraction(9, 10))
    if not probs:
        return (q, None, None)
    return q, quantile(probs, Fraction(1, 2)), quantile(scores, Fraction(1, 2))


def decide(p, score, thresholds):
    q, tp, ti = thresholds
    if not len(p) or not np.isfinite(p).all():
        return None, None, None, "NOT_EVALUABLE"
    v = int(p.argmax())
    top = float(p[v])
    evidence = float(score[v]) if np.isfinite(score[v]) else None
    if np.count_nonzero(p == top) != 1:
        return None, top, None, "TIED_TOP"
    if evidence is None:
        return None, top, None, "NOT_EVALUABLE"
    if tp is None:
        return None, top, evidence, "NO_CAL_TOP"
    accepted = 1-p <= q
    count = np.count_nonzero(accepted)
    if count != 1 or not accepted[v]:
        return None, top, evidence, "EMPTY_SET" if not count else "NOT_SINGLETON_TOP"
    if top < tp:
        return None, top, evidence, "LOW_PROBABILITY"
    if evidence < ti:
        return None, top, evidence, "LOW_EVIDENCE"
    return v, top, evidence, "RANK"


def predict(model, inputs, thresholds):
    x, score = inputs
    return decide(model.probabilities(x), score, thresholds)
