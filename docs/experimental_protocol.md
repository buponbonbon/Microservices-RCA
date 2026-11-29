# Experimental Protocol (Shared Foundation for Plans A, B, and C)

**Last updated:** 2026-11-29  
**Status:** Exploratory draft; NOT locked for confirmatory evaluation. The historical RE1 pilot and its margins are superseded as scientific claims. See the audit disposition below.

---

## 1. Data Contract & Anti-Leakage Guarantees

1. **Unit of independence:** Each failure incident (`case_id`) is one statistical unit. Windows or time prefixes sampled from the same incident are **never** treated as independent observations and **never** split across train, validation, and test sets.
2. **Metadata isolation:** Each incident carries `case_id`, `system_id`, `fault_family`, `dataset_version`, and ground-truth `root_cause_service`. Code-level labels are never mixed into service-level metrics.
3. **Timestamp separation:**
   - `event_time`: timestamp recorded inside the telemetry event/metric/span/log.
   - `arrival_time`: timestamp when the collector/pipeline receives the record (if absent in a dataset, claims are strictly bounded to *event-time causal replay* or explicitly parameterized *simulated ingestion delay*, never claiming production real-time ingestion).
   - `decision_time`: simulated wall-clock evaluation point $t$ relative to the alert anchor $t_{\text{anchor}}$.
   - `fault_injection_time`: oracle reference metadata ONLY. Never exposed to any feature extractor, detector, or RCA baseline under deployment-like protocols.
4. **Forbidden feature sources:** `fault_injection_time`, file paths, scenario/directory names, ground-truth labels, records with `available_time > t`, and normalization statistics computed on validation/test incidents.

## 2. Splits & Evaluation Regimes

- **Primary incident split:** Stratified by `(system_id, fault_family)` at the `case_id` level (`train` / `validation` / `test`), with deterministic random seed logged in config.
- **Cross-system generalization:** Leave-one-system-out (LOSO) evaluation reported whenever compatible across the benchmark's systems (e.g., Online Boutique, Sock Shop, Train Ticket in RCAEval).
- **Hyperparameters & calibration:** All thresholds, confidence calibrators, and policy parameters are fitted strictly on `train` + `validation` before touching `test`.

## 3. Formulations by Plan

### Plan A — Time-Aware Sequential Decision Policy
For incident $i$, candidate services $S_i$, ground-truth service $y_i$, and decision time $t \ge t_{\text{anchor}}$:
- Causal evidence prefix: $E_i(t) = \{e : \text{available\_time}(e) \le t\}$.
- Backend ranking: $r_i(t) = f(E_i(t))$.
- Calibrated top-$k$ correctness confidence: $q_i(t) \in [0, 1]$ (calibrated on `validation`; raw anomaly scores are not treated as probabilities).
- Sequential stopping rule: $\tau_i = \min \{t \in \mathcal{T} : q_i(t) \ge \theta \land \text{constraints}(E_i(t))\}$; otherwise `ABSTAIN` at $T_{\max}$.
- Scenario cost sensitivity:
  $$L_i = c_{\text{wrong}} \cdot \mathbb{I}[\text{stop} \land \text{incorrect}] + c_{\text{wait}} \cdot \text{elapsed\_time}_i + c_{\text{data}} \cdot \text{processed\_data}_i + c_{\text{abstain}} \cdot \mathbb{I}[\text{abstain}]$$
  Reported across Pareto frontiers and explicit cost scenarios (never tuned on test).

### Plan B — Limits of Early RCA
- **B1 (Horizon curves):** Accuracy@$k$ / MRR vs. observation horizon $t \in \mathcal{T}$ on identical incident cohorts, anchors, and candidate sets.
- **B2 (Modality value):** Paired delta when adding metrics/logs/traces on the exact same multi-modality-complete incident subset (eliminating sample composition confounding).
- **B3 (Stratification & equivalence):** Subgroup breakdown by fault family, propagation depth, and system; if near-zero deltas appear, evaluate predefined equivalence/non-inferiority margins with 95% CIs (never treating $p > 0.05$ as equivalence).

### Plan C — Temporal Evaluation Bias Audit
Paired comparison isolating single protocol assumptions while holding incident cohort and RCA backend fixed:
1. **Anchor:** Oracle `fault_injection_time` vs. causal detector `alert_onset`.
2. **Horizon:** Full-incident hindsight vs. causal prefix $E_i(t)$.
3. **Telemetry completeness:** Complete clean traces/metrics vs. predefined missingness / ingestion delay masks.
4. **Generalization scope:** Same-system split vs. held-out system (LOSO).

## 4. Metrics & Statistical Inference

- **Localization:** `Accuracy@1`, `Accuracy@3`, `Accuracy@5`, `Avg@5`, `MRR` (multi-root set metrics if oracle has multiple roots).
- **Decision latency:** Elapsed time from $t_{\text{anchor}}$, decomposed into observation waiting time, compute wall-clock time, and simulated ingestion delay; report `p50`, `p95`, and deadline coverage (never exclude abstentions to artificially lower latency).
- **Reliability:** Risk–coverage curves, selective error rate, Brier score / ECE on held-out incidents.
- **Resource cost:** Telemetry records/bytes processed, wall-clock seconds, peak RAM/CPU utilization.
- **Inference:** Paired effect sizes and 95% bootstrap confidence intervals resampled at the `case_id` level (clustered by system/cohort where appropriate), with multiple-comparison control and pre-registered margins after pilot variance estimation.

## 5. Historical Pilot Variance & Candidate Margins (RE1 Pilot, n_test = 70; superseded)

The following is retained as historical pilot text, not a valid current inference or a pre-registration.

Based on the `RE1-OB + RE1-SS` pilot (`artifacts/pilots/pilot_rcaeval_re1.json`, `train=120 / val=60 / test=70`), before evaluating `RE2`/`RE3` or cross-system LOSO:
- **Non-inferiority margin for Plan A `Accuracy@1` (`seq - fixed_Tmax`):** $\Delta_{\text{NI}} = -0.05$ (5 percentage points). In the RE1 pilot, `nsigma` achieved `+0.029` (95% CI `[-0.043, +0.086]`) and `robust_mad` achieved `+0.043` (95% CI `[0.000, +0.100]`), both satisfying non-inferiority.
- **Minimum meaningful latency reduction for Plan A:** $\ge 60\text{s}$ mean reduction vs. $T_{\max} = 300\text{s}$ (pilot observed `-120.9s` and `-142.7s`).
- **Minimum meaningful anchor-bias threshold for Plan C:** $|\Delta_{\text{anchor}}| \ge 0.10$ AC@1 with 95% CI excluding 0 (pilot observed `+0.443` at `30s` and `+0.214` at `300s` for `nsigma`).

## 6. Audit disposition and remediation requirements (2026-11-29)

[RCA-01.4 closure](audits/RCA-01.4_audit_closure.md) supersedes positive pilot claims. Correct STOP counts are 24/70 and 20/70; neither baseline establishes NI with historical -0.05 candidate. Observation horizon is not end-to-end latency. All RE1 is exploratory after audit. First alert pre-injection in 156/250 is an injection-relative proxy, not production false-alarm rate. Separate incident repeatability, scenario-grouped generalization, and LOSO; account for repeated scenario dependence in inference. Distinguish internal ranking accuracy, correct committed diagnosis, coverage/selective risk, NO_ALERT and ABSTAIN. Align primary confidence to Top-1; compare policies fairly using development-only threshold selection. Freeze justified margins, detector quality criteria and protocol before independently verifying an untouched compatible confirmatory cohort. No operational use of injection time. These are remediation requirements, not claims of implementation or new frozen thresholds.
