"""Uniform RCA ranking contract and CPU-friendly reproducible baselines."""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.data.rcaeval_adapter import extract_service_from_metric_col


@dataclass(frozen=True)
class RankingResult:
    """Standardized output contract for all RCA backends."""

    ranked_services: list[str]
    service_scores: dict[str, float]
    top_score: float
    margin: float
    compute_time_sec: float
    records_processed: int


def _aggregate_service_scores(
    col_scores: dict[str, float],
    candidate_services: tuple[str, ...],
) -> dict[str, float]:
    service_max: dict[str, float] = {s: 0.0 for s in candidate_services}
    for col, score in col_scores.items():
        svc = extract_service_from_metric_col(col)
        if svc in service_max and np.isfinite(score):
            if score > service_max[svc]:
                service_max[svc] = float(score)
    return service_max


def _finalize_ranking(
    service_scores: dict[str, float],
    start_wall: float,
    records_processed: int,
) -> RankingResult:
    ordered = sorted(service_scores.items(), key=lambda kv: (-kv[1], kv[0]))
    ranked = [s for s, _ in ordered]
    top_score = float(ordered[0][1]) if ordered else 0.0
    second_score = float(ordered[1][1]) if len(ordered) > 1 else 0.0
    return RankingResult(
        ranked_services=ranked,
        service_scores=service_scores,
        top_score=top_score,
        margin=max(0.0, top_score - second_score),
        compute_time_sec=time.perf_counter() - start_wall,
        records_processed=records_processed,
    )


def _finite_metric_values(values: pd.Series) -> np.ndarray:
    numeric = pd.to_numeric(values, errors="coerce").to_numpy(dtype=float, na_value=np.nan)
    return numeric[np.isfinite(numeric)]


class NSigmaBaseline:
    """Simple causal N-sigma anomaly baseline comparing post-anchor vs pre-anchor prefix."""

    name = "nsigma"

    def rank(
        self,
        prefix_df: pd.DataFrame,
        candidate_services: tuple[str, ...],
        anchor_time: float,
    ) -> RankingResult:
        t0 = time.perf_counter()
        pre = prefix_df[prefix_df["event_time"] < anchor_time]
        post = prefix_df[prefix_df["event_time"] >= anchor_time]
        if len(pre) < 5 or len(post) < 1:
            return _finalize_ranking({s: 0.0 for s in candidate_services}, t0, len(prefix_df))

        candidates = set(candidate_services)
        col_scores: dict[str, float] = {}
        for col in prefix_df.columns:
            if extract_service_from_metric_col(col) not in candidates:
                continue
            pre_vals = _finite_metric_values(pre[col])
            post_vals = _finite_metric_values(post[col])
            if len(pre_vals) < 2 or not len(post_vals):
                continue
            mu = np.mean(pre_vals)
            sd = np.std(pre_vals)
            if not np.isfinite(mu) or not np.isfinite(sd) or sd < 1e-6:
                col_scores[col] = 0.0
            else:
                z = np.max(np.abs((post_vals - mu) / sd))
                col_scores[col] = float(z) if np.isfinite(z) else 0.0

        svc_scores = _aggregate_service_scores(col_scores, candidate_services)
        return _finalize_ranking(svc_scores, t0, len(prefix_df))


class RobustMADBaseline:
    """Non-parametric robust median/MAD baseline (CPU-friendly BARO-style RobustScorer)."""

    name = "robust_mad"

    def rank(
        self,
        prefix_df: pd.DataFrame,
        candidate_services: tuple[str, ...],
        anchor_time: float,
    ) -> RankingResult:
        t0 = time.perf_counter()
        pre = prefix_df[prefix_df["event_time"] < anchor_time]
        post = prefix_df[prefix_df["event_time"] >= anchor_time]
        if len(pre) < 5 or len(post) < 1:
            return _finalize_ranking({s: 0.0 for s in candidate_services}, t0, len(prefix_df))

        candidates = set(candidate_services)
        col_scores: dict[str, float] = {}
        for col in prefix_df.columns:
            if extract_service_from_metric_col(col) not in candidates:
                continue
            pre_vals = _finite_metric_values(pre[col])
            post_vals = _finite_metric_values(post[col])
            if len(pre_vals) < 2 or not len(post_vals):
                continue
            med = np.median(pre_vals)
            mad = np.median(np.abs(pre_vals - med))
            scale = 1.4826 * mad if mad > 1e-6 else np.std(pre_vals)
            if not np.isfinite(med) or not np.isfinite(scale) or scale < 1e-6:
                col_scores[col] = 0.0
            else:
                # Robust upper-quantile shift rather than single-point spike
                q_shift = np.percentile(np.abs((post_vals - med) / scale), 90)
                col_scores[col] = float(q_shift) if np.isfinite(q_shift) else 0.0

        svc_scores = _aggregate_service_scores(col_scores, candidate_services)
        return _finalize_ranking(svc_scores, t0, len(prefix_df))
