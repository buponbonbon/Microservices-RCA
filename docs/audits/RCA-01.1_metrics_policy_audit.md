# RCA-01.1 — Independent Audit of Metrics, Decision Policy, and Calibration

**Date:** 2026-11-28  
**Repository:** `Microservices-RCA`  
**Baseline Commit:** `827ebdebdb938ddf19fff8fa42c33354cd1589a2` (HEAD matches baseline; working tree clean)  
**Scope:** `scripts/run_pilot.py`, `src/policies/decision_policy.py`, `src/evaluation/metrics.py`, `src/baselines/ranking.py`, `tests/`, `configs/default_pilot.yaml`, `artifacts/pilots/pilot_rcaeval_re1.json`, `docs/experimental_protocol.md`, `docs/go_no_go.md`.

---

## Executive Summary & Validity Conclusion

**Conclusion:** The existing Plan A accuracy, non-inferiority, latency, and reliability claims in `artifacts/pilots/pilot_rcaeval_re1.json`, `docs/experimental_protocol.md`, and `docs/go_no_go.md` (W3–4 `PASS`) are **NOT scientifically valid** in their current form.

All seven suspected issues were **confirmed** as concrete defects in the implementation or evaluation protocol:
- **Critical:** `ABSTAIN` outcomes are credited with $T_{\max}$ rankings in `seq_ac1` (Finding 1), invalidating the reported Plan A non-inferiority claims (Finding 5).
- **High:** Confidence calibration targets Top-3 correctness while the decision policy and primary evaluation use Top-1 (Finding 2); sequential and fixed-window policies are compared without matching coverage or decision semantics (Finding 3); selective accuracy, selective risk, coverage, and unconditional diagnostic success are not distinguished (Finding 4).
- **Medium:** Latency calculations omit `compute_time_sec` and repeated horizon processing (Finding 6); empty rankings, tied scores, and zero-evidence inputs can yield misleading rankings or non-zero confidence (Finding 7).

---

## Detailed Findings

### Finding 1 — `ABSTAIN` Outcomes Incorrectly Contribute to `seq_ac1`
- **Severity:** Critical
- **Locations:**
  - `src/policies/decision_policy.py#L196-L207` (`run_sequential_policy` fallback return)
  - `scripts/run_pilot.py#L151` (`seq_ac1` computation)
- **Expected vs. Actual Behavior:**
  - *Expected:* When `run_sequential_policy` returns `action="ABSTAIN"`, the policy has declined to issue a diagnosis. Under unconditional diagnostic success, an abstention must score `0.0` (or be excluded from `predicted_ranking` / evaluated separately as selective accuracy on `action == "STOP"`).
  - *Actual:* `run_sequential_policy` populates `predicted_ranking=last_r.ranked_services` even when `action="ABSTAIN"`, and `scripts/run_pilot.py#L151` computes `accuracy_at_k(o.predicted_ranking, b.oracle.root_cause_service, 1)` unconditionally for all `seq_outcomes`.
- **Reproduction Evidence:**
  - In `artifacts/pilots/pilot_rcaeval_re1.json`:
    - `nsigma`: `seq_abstain_rate = 0.2714` (19/70), `seq_coverage = 0.7286` (51/70), yet `seq_ac1 = 0.4429` (31/70) > `fixed_tmax_ac1 = 0.4143` (29/70).
    - `robust_mad`: `seq_abstain_rate = 0.2000` (14/70), `seq_coverage = 0.8000` (56/70), yet `seq_ac1 = 0.3571` (25/70) > `fixed_tmax_ac1 = 0.3143` (22/70).
  - If `ABSTAIN` is scored as `0.0`, `nsigma` unconditional `seq_ac1` lies in `[0.1714, 0.4429]` and `robust_mad` in `[0.1571, 0.3571]`.
- **Impact on Research Claims:** Directly invalidates Plan A `Accuracy@1` and non-inferiority claims.
- **Recommended Remediation:** Set `predicted_ranking=[]` (or `None`) when `action == "ABSTAIN"`, or explicitly gate unconditional accuracy on `o.action == "STOP"`.
- **Acceptance Criteria:** Unit test verifying that an `ABSTAIN` outcome contributes `0.0` to unconditional `Accuracy@1` and is excluded from selective `Accuracy@1` denominator.

---

### Finding 2 — Calibration Targets Top-3 While Policy & Evaluation Target Top-1
- **Severity:** High
- **Locations:**
  - `scripts/run_pilot.py#L106` (`val_labels` uses `accuracy_at_k(..., 3)`)
  - `scripts/run_pilot.py#L155` (`seq_y3` uses `accuracy_at_k(..., 3)`)
  - `scripts/run_pilot.py#L167` (`seq_brier_top3`)
  - `src/policies/decision_policy.py#L123,L142-L150` (`run_sequential_policy` checks `q >= theta` and `consecutive_top1`)
- **Expected vs. Actual Behavior:**
  - *Expected:* Calibrated confidence $q$ should estimate the probability of the exact target being evaluated (`Top-1` correctness if the policy stops on `top1` stability and is evaluated on `Accuracy@1`).
  - *Actual:* `ConfidenceCalibrator` is fitted on `Top-3` correctness (`k=3`) and evaluated with `seq_brier_top3`, while `run_sequential_policy` uses `theta=0.60` with `consecutive_top1` and `run_pilot.py` evaluates `Accuracy@1`.
- **Impact on Research Claims:** Reported `seq_brier_top3` (`0.2294` for `nsigma`, `0.2133` for `robust_mad`) does not measure Top-1 reliability, and `theta=0.60` thresholds Top-3 probability rather than Top-1 probability.
- **Recommended Remediation:** Align calibration target (`k=1`), Brier/ECE evaluation (`k=1`), and policy stopping criterion, or explicitly separate Top-1 and Top-3 policies.
- **Acceptance Criteria:** `ConfidenceCalibrator.fit` and `brier_score` use `k=1` when the primary decision and evaluation metric is `Accuracy@1`.

---

### Finding 3 — Sequential and Fixed-Window Policies Compared Under Unequal Coverage
- **Severity:** High
- **Locations:**
  - `src/policies/decision_policy.py#L85-L115` (`run_fixed_window_policy`: 100% coverage, always `STOP`)
  - `src/policies/decision_policy.py#L118-L207` (`run_sequential_policy`: 72.86% / 80.00% coverage)
  - `scripts/run_pilot.py#L140-L166` (`paired_ac1_diff_seq_minus_fixed`, `paired_latency_diff_seq_minus_fixed`)
- **Expected vs. Actual Behavior:**
  - *Expected:* Selective policies with abstention must be compared against baselines at matched coverage (e.g., risk-coverage curves, or fixed-window with matched confidence thresholding) or via unconditional diagnostic success where abstention incurs a defined penalty/zero credit.
  - *Actual:* `run_pilot.py` pairs a 72.9%/80.0% coverage selective policy directly against a 100% coverage fixed-window policy.
- **Impact on Research Claims:** Invalidates direct paired comparisons of `seq_ac1` vs `fixed_tmax_ac1`.
- **Recommended Remediation:** Report matched-coverage comparisons (e.g., fixed-window $T_{\max}$ with confidence abstention at matched coverage) alongside unconditional accuracy and risk-coverage curves.
- **Acceptance Criteria:** Evaluation outputs include matched-coverage paired comparisons and full risk-coverage curves.

---

### Finding 4 — Selective Accuracy, Selective Risk, Coverage, and Unconditional Success Not Distinguished
- **Severity:** High
- **Locations:**
  - `src/evaluation/metrics.py#L1-L66` (missing selective risk/coverage functions despite module docstring)
  - `scripts/run_pilot.py#L157-L169`
- **Expected vs. Actual Behavior:**
  - *Expected:* Separate reporting of: (a) **Coverage** ($P(\text{STOP})$), (b) **Selective Accuracy** ($P(\text{correct} \mid \text{STOP})$), (c) **Selective Risk** ($1 - \text{Selective Accuracy}$), and (d) **Unconditional Diagnostic Success** ($P(\text{STOP} \land \text{correct})$).
  - *Actual:* `metrics.py` implements none of these; `run_pilot.py` only reports `seq_ac1` (conflating `STOP` and `ABSTAIN`), `seq_abstain_rate`, and `seq_coverage`.
- **Impact on Research Claims:** Obscures the true trade-off between abstention and diagnostic accuracy.
- **Recommended Remediation:** Implement `selective_accuracy`, `selective_risk`, `unconditional_accuracy`, and `risk_coverage_curve` in `src/evaluation/metrics.py` and report all four in `run_pilot.py`.
- **Acceptance Criteria:** Unit tests in `tests/` verify each metric's exact behavior on synthetic `STOP`/`ABSTAIN` outcomes.

---

### Finding 5 — Non-Inferiority Conclusions Are Not Justified
- **Severity:** Critical
- **Locations:**
  - `docs/experimental_protocol.md#L57-L60`
  - `docs/go_no_go.md#L44`
  - `artifacts/pilots/pilot_rcaeval_re1.json#L85-L94,L166-L175`
- **Expected vs. Actual Behavior:**
  - *Expected:* Non-inferiority margins must be pre-registered independently of the test outcome, and tested on valid, uninflated metrics.
  - *Actual:* The $\Delta_{\text{NI}} = -0.05$ margin in `experimental_protocol.md` was documented alongside the RE1 pilot results (`nsigma` CI `[-0.0429, +0.0857]`, `robust_mad` CI `[0.0000, +0.1000]`), and both CIs were computed using the buggy `seq_ac1` that credits `ABSTAIN` outcomes with $T_{\max}$ rankings.
- **Impact on Research Claims:** The W3–4 `PASS` decision in `docs/go_no_go.md` is unsupported.
- **Recommended Remediation:** Revoke the W3–4 `PASS` status for Plan A non-inferiority until Findings 1–4 are fixed and re-evaluated on a held-out split.
- **Acceptance Criteria:** Updated `go_no_go.md` and `experimental_protocol.md` reflecting corrected metrics and pre-registered margins.

---

### Finding 6 — Latency and Resource-Cost Calculations Omit Compute Time and Repeated Processing
- **Severity:** Medium
- **Locations:**
  - `scripts/run_pilot.py#L152-L153` (`fixed_lat`, `seq_lat` use only `o.decision_horizon_sec`)
  - `src/policies/decision_policy.py#L141,L170,L204` (`total_compute` accumulates `r.compute_time_sec` across horizons, but is never reported)
- **Expected vs. Actual Behavior:**
  - *Expected:* Per `experimental_protocol.md#L52`, decision latency should decompose observation waiting time, compute wall-clock time, and simulated ingestion delay; resource cost should report `records_processed` and `compute_time_sec`.
  - *Actual:* `run_pilot.py` only compares `decision_horizon_sec` (observation waiting time) and omits `compute_time_sec` and `records_processed` from `plan_a_vs_fixed_tmax`.
- **Impact on Research Claims:** Understates sequential policy compute overhead (evaluating up to 5 horizons vs. 1 for fixed-window).
- **Recommended Remediation:** Report `observation_wait_sec`, `compute_time_sec`, `total_latency_sec`, and `records_processed` in `plan_a_vs_fixed_tmax`.
- **Acceptance Criteria:** `pilot_rcaeval_re1.json` schema includes decomposed latency and compute cost fields.

---

### Finding 7 — Empty Rankings, Tied Scores, and Zero-Evidence Confidence
- **Severity:** Medium
- **Locations:**
  - `src/baselines/ranking.py#L39-L55` (`_finalize_ranking`)
  - `src/policies/decision_policy.py#L78-L82,L144-L150,L196`
- **Expected vs. Actual Behavior:**
  - *Expected:* Ties (e.g., all `0.0` when `len(pre) < 5` or `len(post) < 1`) should not silently privilege alphabetically first services; empty `horizon_grid` or invalid `theta`/`stability_steps` should raise `ValueError`; zero-evidence rankings (`records_processed == 0` or `top_score == 0.0`) should not receive positive calibrated confidence.
  - *Actual:* `_finalize_ranking` breaks ties alphabetically (`key=lambda kv: (-kv[1], kv[0])`); `ConfidenceCalibrator.predict_proba` returns a non-zero intercept/prior even when `top_score == 0.0` and `records_processed == 0`; `run_sequential_policy` raises `IndexError` on empty `horizon_grid` and lacks parameter validation.
- **Impact on Research Claims:** Can cause spurious `STOP` decisions or alphabetical bias on low-evidence prefixes.
- **Recommended Remediation:** Add input validation in `run_sequential_policy`, return `0.0` confidence when `ranked_services` is empty or `top_score <= 0.0`, and document/randomize tie-breaking.
- **Acceptance Criteria:** Unit tests covering empty `horizon_grid`, empty `ranked_services`, all-zero tied scores, and invalid `theta`.

---

## Tests Executed, Limitations, and Unresolved Questions

- **Git Verification:** `git -C Microservices-RCA rev-parse HEAD` = `827ebdebdb938ddf19fff8fa42c33354cd1589a2`; `git status -s` = clean; `git diff --stat 827ebdebdb938ddf19fff8fa42c33354cd1589a2` = empty.
- **Existing Test Suite:** Attempted `pytest -q` and `python -m unittest discover -s Microservices-RCA/tests -p "test_*.py" -v`. Both failed in the active environment due to missing `pytest`, `numpy`, and `pandas` packages (`ModuleNotFoundError: No module named 'numpy'`, `No module named 'pandas'`).
- **Diagnostic Reproduction:** Executed isolated stdlib Python script (`reproduce_audit.py`) against `artifacts/pilots/pilot_rcaeval_re1.json` to verify all arithmetic and unconditional `seq_ac1` bounds.
- **Unresolved Questions:**
  1. Exact unconditional `seq_ac1` values on the 70 RE1 test cases (requires re-scoring `seq_outcomes` with `ABSTAIN=0` in an environment with `numpy`/`pandas`/`scikit-learn`).
  2. Whether `detect_causal_alert_onset` (`156/250` early false alarms in `pilot_rcaeval_re1.json#L8`) also confounds Plan A/B/C; this was outside the immediate Plan A metrics/policy scope but warrants a separate audit.
