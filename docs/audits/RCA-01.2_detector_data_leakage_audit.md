# RCA-01.2 — Independent Dataset, Alert Detector, and Data Leakage Audit

**Date:** 2026-11-28  
**Repository:** `Microservices-RCA`  
**Audit Commit Baseline:** `291d20e398791f122e9bf079fcbf753ca80b5fee`  
**Original Implementation Baseline:** `827ebdebdb938ddf19fff8fa42c33354cd1589a2`  
**Artifacts:** [RCA-01.2_evidence.json](../../artifacts/audits/RCA-01.2_evidence.json), [RCA-01.2_alert_diagnostics.csv](../../artifacts/audits/RCA-01.2_alert_diagnostics.csv)

---

## Executive Summary & Go/No-Go Readiness Conclusion

**Conclusion:** While raw dataset checksums, oracle metadata isolation (`IncidentRecord` vs `IncidentOracle`), and `CausalTelemetryGate` prefix invariance are sound, **detector quality and split independence are NOT sufficient** to proceed to corrected pilot experiments without remediation:
1. **Alert Detector Failure (Critical):** The causal alert detector triggers **156/250 (62.4%) pre-injection false alarms** (`median = -218.0s`, `min = -1979.0s`). For **151/250 (60.4%)** incidents at `30s` and **129/250 (51.6%)** at `120s`, the **entire diagnostic horizon completes before the fault is even injected**. Consequently, Plan A, B, and C causal-anchor results are dominated by pre-fault noise rather than fault localization.
2. **Repeated-Scenario Split Confounding (High):** The 250 incidents comprise **50 distinct `(system_id, root_cause_service, fault_family)` scenarios × 5 repeated runs**. Because `split_incidents_stratified` splits by `case_id`, **36/50** scenarios in `train` and **28/50** in `val` also appear in `test`.
3. **RCA-01.1 Runtime Verification (Critical):** On the actual 70 RE1 test cases, scoring `ABSTAIN` as `0.0` (unconditional diagnostic success) drops `seq_ac1` from `0.4429` to **`0.3429`** (`nsigma`, paired diff `-0.0714`, 95% CI `[-0.1714, +0.0143]`) and from `0.3571` to **`0.2857`** (`robust_mad`, paired diff `-0.0286`, 95% CI `[-0.1143, +0.0504]`). **Both baselines fail the `-0.05` non-inferiority margin.**

---

## Phase 0 — Python Environment Recovery & Existing Test Results

- **Interpreter:** `Microservices-RCA\.venv\Scripts\python.exe` (created from `D:\Environment_Code\python.exe`, **Python 3.11.4**).
- **Installed Core Dependencies (`requirements.txt`):**
  - `numpy==2.4.6`, `pandas==3.1.1`, `scipy==1.17.1`, `scikit-learn==1.9.1`, `psutil==7.2.2`, `pytest==9.2.0`
- **Command & Result:** `Microservices-RCA\.venv\Scripts\python.exe -m pytest -q` → **`7 passed in 6.41s`** (`tests/test_no_leakage.py`: 4 passed; `tests/test_splits_and_metrics.py`: 3 passed).

---

## Phase 1 — Dataset and Oracle Audit (`data/raw/rcaeval/`)

- **Checksums & Counts:** `RE1-OB.zip` (`30,966,778` bytes, MD5 `47cce26ed24140e8974e68f9db2a5e9c`) and `RE1-SS.zip` (`79,089,075` bytes, MD5 `d2b15cbd3bb3cf6ec5f3cc65f7fac225`) match `artifacts/manifests/rcaeval_sample_download.json`. `load_rcaeval_suite` loaded `125` `RE1-OB` + `125` `RE1-SS` = `250` incidents (`0` failed, `250` unique `case_id`s).
- **Oracle & Candidate Services:** `root_cause_service` is present in `candidate_services` for all `250/250` incidents. `fault_family` is balanced (`cpu`: 50, `delay`: 50, `disk`: 50, `loss`: 50, `mem`: 50). Median sampling interval is `1.0s`; pre-injection duration is `360.0s–2100.0s` (median `360.0s`), post-injection finite telemetry duration is `246.0s–2100.0s` (median `360.0s`).
- **Finding D-01 (Medium) — `NaN` Timestamps in 5 RE1 Incidents:**
  - *Location:* `src/data/rcaeval_adapter.py#L129`
  - *Observation:* `5` incidents (`online_boutique_2166f1faba27`, `online_boutique_8e9d7c37b897`, `online_boutique_265e5f4b473d`, `sock_shop_a8c5777a5f1d`, `sock_shop_dce8dda1f2f0`) contain `8` to `262` `NaN` values in `event_time`. `sort_values("event_time")` places `NaN`s at the end (`t_last = nan`).
  - *Remediation:* Drop or flag rows with non-finite `event_time` in `load_rcaeval_suite` and log counts in manifests.
  - *Acceptance Criteria:* `0` non-finite `event_time` values in loaded `IncidentRecord.telemetry`.
- **Finding D-02 (High) — Repeated-Scenario Overlap Across Train/Val/Test Splits:**
  - *Location:* `src/data/rcaeval_adapter.py#L158-L184` (`split_incidents_stratified`)
  - *Observation:* The `250` incidents come from `50` `(system_id, root_cause_service, fault_family)` scenarios × `5` runs each. Splitting at `case_id` level yields `36/50` scenarios shared between `train` and `test`, and `28/50` between `val` and `test`.
  - *Impact:* Same-scenario runs share identical service topology, fault type, and metric signatures, inflating generalization estimates.
  - *Remediation:* Add scenario-grouped splitting (`GroupKFold` / scenario-level split) alongside incident-level splitting and LOSO.
  - *Acceptance Criteria:* Zero `(system_id, root_cause_service, fault_family)` overlap in scenario-grouped evaluation splits.

---

## Phase 2 — Alert Detector Audit (`src/replay/causal_gate.py`)

- **Reproducibility:** Exact reproduction of `pilot_rcaeval_re1.json` counts: **`250` total = `156` pre-injection alerts (62.4%) + `91` post-injection alerts (36.4%) + `3` missed alerts (1.2%)**.
- **Finding A-01 (Critical) — Pre-Injection False Alarms Invalidate Causal Horizons:**
  - *Location:* `src/replay/causal_gate.py#L27-L87`, `scripts/run_pilot.py#L48-L65`
  - *Expected vs. Actual:* A causal alert detector should rarely fire before fault injection. Instead, `156/250` alerts fire before `fault_injection_time` (`min = -1979.0s`, `p25 = -1705.0s`, `median = -218.0s`, `p75 = -146.0s`, `max = -3.0s`).
  - *Complete Horizons Before Fault:* `153/250` (`10s`), `151/250` (`30s`), `143/250` (`60s`), `129/250` (`120s`), and `47/250` (`300s`) complete their **entire** observation window before `fault_injection_time`.
  - *Concentration & Root Causes:* Early alerts occur in both systems (`online_boutique`: `74/125`, `sock_shop`: `82/125`) and all 5 fault families (`cpu`: 44, `mem`: 40, `disk`: 26, `loss`: 24, `delay`: 22). Top triggering metrics include `node-memory-active-bytes` (`93` cases — a drifting memory counter not filtered by `endswith("total")` / `"-total"`), `istio-latency-99` (`56`), `latency` (`55`), `cpu` (`48`), and `latency-90` (`45`), compounded by `consecutive_steps=1`.
  - *Impact on Plans A, B, C:* Plan C's reported `+0.386..+0.443` "anchor bias" at `30s` primarily measures the fact that `60.4%` of causal-anchor `30s` windows contain **zero post-fault data**; Plan A & B causal results are similarly degraded.
  - *Remediation:* Require `consecutive_steps >= 3`, filter non-stationary/drifting resource counters on `train+val` only, and report Plan C both with oracle-vs-realistic detector and with detector false-alarm rate explicitly bounded.
  - *Acceptance Criteria:* Pre-injection false-alarm rate on held-out `val` incidents reduced below a pre-registered threshold (e.g., `< 10%`) without using test oracle timestamps.
- **Finding A-02 (Medium) — Inconsistent Missed-Alert Fallback Anchors:**
  - *Location:* `scripts/run_pilot.py#L95` (`iloc[min(30, len-1)]`) vs. `scripts/replay_cli.py#L45` (`iloc[min(120, len-1)]`)
  - *Expected vs. Actual:* Missed alerts (`3/250`) should be logged and either treated as missed/abstained or given a consistent fallback, rather than silently anchored at `t_min + 30s` (which is `~330s+` before `fault_injection_time`).
  - *Acceptance Criteria:* Unified missed-alert handling across `run_pilot.py` and `replay_cli.py`, with missed-alert cases explicitly separated in metrics.

---

## Phase 3 — Independent Leakage Verification

- **Passed Checks:**
  - `IncidentRecord` exposes no oracle fields (`root_cause_service`, `fault_injection_time`, `fault_family`).
  - `CausalTelemetryGate.slice_prefix` enforces `event_time + simulated_ingestion_delay <= decision_time` and excludes `NaN` timestamps.
  - Real-data prefix invariance (`5` RE1 incidents × `2` baselines = `10` checks): `0` failures when corrupting all telemetry `> decision_time`.
  - Train/val/test `case_id`s are disjoint; `ConfidenceCalibrator` is fitted strictly on `splits["val"]`.
- **Finding L-01 (Medium) — `detect_causal_alert_onset` Ignores `simulated_ingestion_delay`:**
  - *Location:* `src/replay/causal_gate.py#L27-L87`
  - *Observation:* `detect_causal_alert_onset` operates directly on `record.telemetry["event_time"]` and has no `simulated_ingestion_delay` parameter, so alert anchor timestamps are always `event_time` rather than `available_time`.
  - *Remediation:* Add `simulated_ingestion_delay` to `detect_causal_alert_onset` (returning `times[idx] + simulated_ingestion_delay`) so delayed-ingestion experiments shift both detection and slicing consistently.
  - *Acceptance Criteria:* Unit test verifying `detect_causal_alert_onset(..., simulated_ingestion_delay=d)` shifts returned anchor by `+d`.

---

## RCA-01.1 Pending Runtime Verification Status

Executed on the 70 RE1 test incidents in `.venv` (`seed=42`):

| Baseline | `fixed_tmax_ac1` | `buggy_seq_ac1` (reported) | `unconditional_seq_ac1` (`ABSTAIN=0`) | `paired_uncond_diff` (95% CI) | `selective_seq_ac1` (`STOP` only) | `seq_brier_top1` (Top-3 cal.) |
|---|---:|---:|---:|---|---:|---:|
| `nsigma` | `0.4143` | `0.4429` | **`0.3429`** | `-0.0714` (`[-0.1714, +0.0143]`) | `0.4706` (51/70) | `0.3538` |
| `robust_mad` | `0.3143` | `0.3571` | **`0.2857`** | `-0.0286` (`[-0.1143, +0.0504]`) | `0.3571` (56/70) | `0.3338` |

Both baselines **fail** the `-0.05` non-inferiority margin once `ABSTAIN` outcomes (`19` for `nsigma`, `14` for `robust_mad`) are no longer credited with $T_{\max}$ rankings.
