"""Decision policies (Fixed-Window, Confidence-Threshold, Sequential STOP/WAIT/ABSTAIN) and validation calibration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
from sklearn.linear_model import LogisticRegression

from src.baselines.ranking import RankingResult


ActionType = Literal["STOP", "WAIT", "ABSTAIN"]


@dataclass(frozen=True)
class DecisionStep:
    """Single step in a sequential diagnostic trajectory."""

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
    """Final outcome of a policy on one incident."""

    case_id: str
    action: Literal["STOP", "ABSTAIN"]
    decision_horizon_sec: float
    predicted_ranking: list[str]
    calibrated_confidence: float
    compute_time_sec: float
    records_processed: int
    trace: list[DecisionStep]


class ConfidenceCalibrator:
    """Calibrates raw ranking features (top_score, margin, log_records) on validation incidents."""

    def __init__(self) -> None:
        self._model = LogisticRegression(C=1.0, solver="lbfgs")
        self._fitted = False
        self._fallback_prior = 0.2

    @staticmethod
    def _features(ranking: RankingResult) -> np.ndarray:
        return np.array(
            [
                np.log1p(max(0.0, ranking.top_score)),
                np.log1p(max(0.0, ranking.margin)),
                np.log1p(max(0, ranking.records_processed)),
            ],
            dtype=float,
        )

    def fit(self, rankings: list[RankingResult], is_correct_topk: list[int]) -> None:
        y = np.asarray(is_correct_topk, dtype=int)
        if len(y) == 0:
            self._fitted = False
            return
        self._fallback_prior = float(np.mean(y))
        if len(np.unique(y)) < 2 or len(y) < 10:
            self._fitted = False
            return
        X = np.vstack([self._features(r) for r in rankings])
        self._model.fit(X, y)
        self._fitted = True

    def predict_proba(self, ranking: RankingResult) -> float:
        if not self._fitted:
            return self._fallback_prior
        X = self._features(ranking).reshape(1, -1)
        return float(self._model.predict_proba(X)[0, 1])


def run_fixed_window_policy(
    case_id: str,
    horizon_grid: list[float],
    rankings_by_horizon: dict[float, RankingResult],
    calibrator: ConfidenceCalibrator,
    target_horizon_sec: float,
) -> PolicyOutcome:
    """Always stops at target_horizon_sec."""
    r = rankings_by_horizon[target_horizon_sec]
    q = calibrator.predict_proba(r)
    step = DecisionStep(
        horizon_sec=target_horizon_sec,
        action="STOP",
        calibrated_confidence=q,
        top_service=r.ranked_services[0] if r.ranked_services else None,
        ranked_services=r.ranked_services,
        margin=r.margin,
        compute_time_sec=r.compute_time_sec,
        records_processed=r.records_processed,
        reason=f"Fixed window at {target_horizon_sec}s",
    )
    return PolicyOutcome(
        case_id=case_id,
        action="STOP",
        decision_horizon_sec=target_horizon_sec,
        predicted_ranking=r.ranked_services,
        calibrated_confidence=q,
        compute_time_sec=r.compute_time_sec,
        records_processed=r.records_processed,
        trace=[step],
    )


def run_sequential_policy(
    case_id: str,
    horizon_grid: list[float],
    rankings_by_horizon: dict[float, RankingResult],
    calibrator: ConfidenceCalibrator,
    theta: float = 0.65,
    min_margin: float = 0.0,
    stability_steps: int = 1,
) -> PolicyOutcome:
    """Sequential STOP / WAIT / ABSTAIN policy over causal horizons.

    Requires calibrated confidence >= theta, score margin >= min_margin, and
    top-1 service consistency for `stability_steps` consecutive horizons.
    """
    trace: list[DecisionStep] = []
    total_compute = 0.0
    consecutive_top1 = 0
    prev_top1: str | None = None

    sorted_horizons = sorted(horizon_grid)
    for idx, h in enumerate(sorted_horizons):
        r = rankings_by_horizon[h]
        q = calibrator.predict_proba(r)
        total_compute += r.compute_time_sec
        top1 = r.ranked_services[0] if r.ranked_services else None

        if top1 is not None and top1 == prev_top1:
            consecutive_top1 += 1
        else:
            consecutive_top1 = 1 if top1 is not None else 0
        prev_top1 = top1

        ready = (q >= theta) and (r.margin >= min_margin) and (consecutive_top1 >= stability_steps)
        if ready:
            step = DecisionStep(
                horizon_sec=h,
                action="STOP",
                calibrated_confidence=q,
                top_service=top1,
                ranked_services=r.ranked_services,
                margin=r.margin,
                compute_time_sec=r.compute_time_sec,
                records_processed=r.records_processed,
                reason=f"q={q:.3f}>={theta:.2f}, margin={r.margin:.3f}>={min_margin:.2f}, stable={consecutive_top1}",
            )
            trace.append(step)
            return PolicyOutcome(
                case_id=case_id,
                action="STOP",
                decision_horizon_sec=h,
                predicted_ranking=r.ranked_services,
                calibrated_confidence=q,
                compute_time_sec=total_compute,
                records_processed=r.records_processed,
                trace=trace,
            )

        is_last = idx == len(sorted_horizons) - 1
        action: ActionType = "ABSTAIN" if is_last else "WAIT"
        reason = (
            f"Abstained at T_max={h}s (q={q:.3f}<{theta:.2f} or unstable)"
            if is_last
            else f"Waiting at {h}s (q={q:.3f}, stable={consecutive_top1})"
        )
        trace.append(
            DecisionStep(
                horizon_sec=h,
                action=action,
                calibrated_confidence=q,
                top_service=top1,
                ranked_services=r.ranked_services,
                margin=r.margin,
                compute_time_sec=r.compute_time_sec,
                records_processed=r.records_processed,
                reason=reason,
            )
        )

    last_h = sorted_horizons[-1]
    last_r = rankings_by_horizon[last_h]
    return PolicyOutcome(
        case_id=case_id,
        action="ABSTAIN",
        decision_horizon_sec=last_h,
        predicted_ranking=last_r.ranked_services,
        calibrated_confidence=trace[-1].calibrated_confidence,
        compute_time_sec=total_compute,
        records_processed=last_r.records_processed,
        trace=trace,
    )
