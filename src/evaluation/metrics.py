"""Evaluation metrics, selective risk-coverage, and incident-level paired bootstrap CIs."""

from __future__ import annotations

import numpy as np


def accuracy_at_k(ranked_services: list[str], root_cause: str, k: int) -> float:
    return 1.0 if root_cause in ranked_services[:k] else 0.0


def mrr_score(ranked_services: list[str], root_cause: str) -> float:
    for idx, svc in enumerate(ranked_services, start=1):
        if svc == root_cause:
            return 1.0 / idx
    return 0.0


def avg_at_5(ranked_services: list[str], root_cause: str) -> float:
    return float(np.mean([accuracy_at_k(ranked_services, root_cause, k) for k in range(1, 6)]))


def brier_score(probs: list[float], outcomes: list[int]) -> float:
    p = np.asarray(probs, dtype=float)
    y = np.asarray(outcomes, dtype=float)
    return float(np.mean((p - y) ** 2))


def paired_bootstrap_ci(
    values_a: list[float],
    values_b: list[float],
    n_resamples: int = 1000,
    confidence: float = 0.95,
    seed: int = 42,
) -> dict[str, float]:
    """Paired bootstrap CI for mean(values_a - values_b) at the incident level."""
    a = np.asarray(values_a, dtype=float)
    b = np.asarray(values_b, dtype=float)
    if len(a) != len(b):
        raise ValueError("Paired arrays must have identical length")
    n = len(a)
    if n == 0:
        return {"mean_diff": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    diffs = a - b
    rng = np.random.default_rng(seed)
    boot_means = np.empty(n_resamples, dtype=float)
    for i in range(n_resamples):
        idx = rng.integers(0, n, size=n)
        boot_means[i] = np.mean(diffs[idx])
    alpha = (1.0 - confidence) / 2.0
    return {
        "mean_diff": float(np.mean(diffs)),
        "ci_low": float(np.quantile(boot_means, alpha)),
        "ci_high": float(np.quantile(boot_means, 1.0 - alpha)),
    }


def summarize_latency(latencies: list[float]) -> dict[str, float]:
    arr = np.asarray(latencies, dtype=float)
    if len(arr) == 0:
        return {"p50": 0.0, "p95": 0.0, "mean": 0.0}
    return {
        "p50": float(np.percentile(arr, 50)),
        "p95": float(np.percentile(arr, 95)),
        "mean": float(np.mean(arr)),
    }
