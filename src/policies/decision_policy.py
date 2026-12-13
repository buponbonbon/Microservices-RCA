"""Decision semantics; confidence fitting lifecycle remains RCA-03."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Literal
import numpy as np
from sklearn.linear_model import LogisticRegression
from src.baselines.ranking import RankingResult

ActionType = Literal["STOP", "WAIT", "ABSTAIN"]

@dataclass(frozen=True)
class DecisionStep:
    horizon_sec: float
    action: ActionType
    calibrated_confidence: float
    top_service: str | None
    ranked_services: list[str]
    margin: float
    compute_time_sec: float
    records_processed: int
    reason: str

@dataclass(frozen=True)
class PolicyOutcome:
    case_id: str
    action: Literal["STOP", "ABSTAIN", "NO_ALERT"]
    decision_horizon_sec: float
    predicted_ranking: list[str]
    calibrated_confidence: float
    compute_time_sec: float
    records_processed: int
    trace: list[DecisionStep]
    execution_mode: str = "precomputed_offline"

class ConfidenceCalibrator:
    """Legacy calibration interface; RCA-03 will replace its lifecycle."""
    def __init__(self):
        self._model = LogisticRegression(C=1.0, solver="lbfgs")
        self._fitted = False
        self._fallback_prior = 0.2

    @staticmethod
    def _features(ranking):
        return np.array([np.log1p(max(0.0, ranking.top_score)),
                         np.log1p(max(0.0, ranking.margin)),
                         np.log1p(max(0, ranking.records_processed))], dtype=float)

    def fit(self, rankings, is_correct_topk):
        y = np.asarray(is_correct_topk, dtype=int)
        if len(y) == 0:
            self._fitted = False
            return
        self._fallback_prior = float(np.mean(y))
        if len(np.unique(y)) < 2 or len(y) < 10:
            self._fitted = False
            return
        self._model.fit(np.vstack([self._features(r) for r in rankings]), y)
        self._fitted = True

    def predict_proba(self, ranking):
        if not self._fitted:
            return self._fallback_prior
        return float(self._model.predict_proba(self._features(ranking).reshape(1,-1))[0,1])

def _number(value, name):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)) or not np.isfinite(value) or value < 0:
        raise ValueError(f"Invalid {name}")
    return float(value)

def _prob(value):
    value = _number(value, "confidence or threshold")
    if value > 1:
        raise ValueError("Probability must be in [0,1]")
    return value

def _grid(horizons, rankings):
    grid = [_number(h, "horizon") for h in horizons]
    if not grid or grid != sorted(set(grid)) or set(rankings) != set(grid):
        raise ValueError("Require nonempty strictly increasing unique horizons and matching rankings")
    return grid

def _eligible(r):
    top, margin = _number(r.top_score, "top score"), _number(r.margin, "margin")
    _number(r.compute_time_sec, "compute time")
    if isinstance(r.records_processed, (bool, np.bool_)) or not isinstance(r.records_processed, (int, np.integer)) or r.records_processed < 0:
        raise ValueError("Invalid row count")
    scores = {k: _number(v, "service score") for k, v in r.service_scores.items()}
    ordered = sorted(scores, key=lambda k: (-scores[k], k))
    if r.ranked_services != ordered:
        raise ValueError("Inconsistent ranking ordering or membership")
    expected = scores[ordered[0]] if ordered else 0.0
    gap = expected - (scores[ordered[1]] if len(ordered)>1 else 0.0)
    if not np.isclose(top, expected) or not np.isclose(margin, gap):
        raise ValueError("Inconsistent ranking summary")
    return bool(ordered and top > 0 and gap > 0 and margin > 0 and r.records_processed > 0)

def _step(h, r, q, action, reason):
    return DecisionStep(h, action, q, r.ranked_services[0] if r.ranked_services else None,
                        list(r.ranked_services), r.margin, r.compute_time_sec, r.records_processed, reason)

def _outcome(case_id, trace):
    last = trace[-1]
    return PolicyOutcome(case_id, last.action, last.horizon_sec,
                         list(last.ranked_services) if last.action == "STOP" else [],
                         last.calibrated_confidence, sum(s.compute_time_sec for s in trace),
                         last.records_processed, trace)

def no_alert_outcome(case_id, observation_deadline_sec):
    """No alert: supplied observation deadline, not alert-relative time."""
    return PolicyOutcome(case_id, "NO_ALERT", _number(observation_deadline_sec, "deadline"), [], 0.0, 0.0, 0, [])

def run_fixed_window_policy(case_id, horizon_grid, rankings_by_horizon, calibrator, target_horizon_sec, theta=None):
    """Fixed ranking comparator; fixed selective comparator when theta is supplied."""
    grid = _grid(horizon_grid, rankings_by_horizon)
    target = _number(target_horizon_sec, "target")
    if target not in grid:
        raise ValueError("Target not in grid")
    theta = None if theta is None else _prob(theta)
    r = rankings_by_horizon[target]
    eligible = _eligible(r)
    q = _prob(calibrator.predict_proba(r)) if eligible else 0.0
    stop = eligible and (theta is None or q >= theta)
    return _outcome(case_id, [_step(target, r, q, "STOP" if stop else "ABSTAIN",
                                    "fixed window" if stop else "no unique evidence or below threshold")])

def run_sequential_policy(case_id, horizon_grid, rankings_by_horizon, calibrator, theta=0.65, min_margin=0.0, stability_steps=1):
    """Precomputed offline simulation; not actual online compute measurement."""
    grid = _grid(horizon_grid, rankings_by_horizon)
    theta, min_margin = _prob(theta), _number(min_margin, "min margin")
    if isinstance(stability_steps, (bool, np.bool_)) or not isinstance(stability_steps, (int, np.integer)) or stability_steps < 1:
        raise ValueError("Invalid stability steps")
    trace, prev, consecutive = [], None, 0
    for i, h in enumerate(grid):
        r = rankings_by_horizon[h]
        eligible = _eligible(r)
        # Zero is a no-evidence sentinel, not calibrated probability.
        q = _prob(calibrator.predict_proba(r)) if eligible else 0.0
        top = r.ranked_services[0] if eligible else None
        consecutive = (consecutive + 1 if top == prev else 1) if top is not None else 0
        prev = top
        stop = eligible and q >= theta and r.margin >= min_margin and consecutive >= stability_steps
        action = "STOP" if stop else "ABSTAIN" if i == len(grid)-1 else "WAIT"
        trace.append(_step(h, r, q, action, "criteria met" if stop else "no unique evidence or criteria not met"))
        if stop:
            break
    return _outcome(case_id, trace)

def run_confidence_only_policy(case_id, horizon_grid, rankings_by_horizon, calibrator, theta=0.65):
    return run_sequential_policy(case_id, horizon_grid, rankings_by_horizon, calibrator, theta=theta)
