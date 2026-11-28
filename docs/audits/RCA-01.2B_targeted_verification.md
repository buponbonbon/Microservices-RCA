# RCA-01.2B — Targeted Verification and Audit Closure

**Date:** 2026-11-29  
**Repository:** `Microservices-RCA`  
**Baseline Commit:** `826c52cf79033f0d3647f0fb4061b40010488a3d`  
**Reproducible Script:** [run_rca_01_2b_verification.py](../../scripts/audits/run_rca_01_2b_verification.py)  
**Evidence Artifacts:** [RCA-01.2B_evidence.json](../../artifacts/audits/RCA-01.2B_evidence.json), [RCA-01.2B_policy_outcomes.csv](../../artifacts/audits/RCA-01.2B_policy_outcomes.csv)

---

## 1. Targeted Verification Results (Tasks 1–9)

### Task 1 — Pre-Injection Alert Breakdown & Horizon Completion Relative to Injection
The `156` pre-injection alerts (`62.4%` of `250`) are distributed across all three splits, both systems, and all five fault families:
- **By split:** `train`: `74/120` (`61.7%`); `val`: `44/60` (`73.3%`); `test`: `38/70` (`54.3%`).
- **By system & split:** `online_boutique` (`36` train / `19` val / `19` test); `sock_shop` (`38` train / `25` val / `19` test).
- **By fault family (test):** `cpu`: `13`, `mem`: `11`, `delay`: `6`, `disk`: `4`, `loss`: `4`.
- **Horizon completion (`t_det + h` vs `inject_time`):**

| Horizon `h` (s) | Strictly Before (`< inject`) | Exactly At (`== inject`) | Total At/Before (`<= inject`) | After (`> inject`) |
|---:|---:|---:|---:|---:|
| `10` | `153` | `0` | `153` (`61.2%`) | `3` |
| `30` | `151` | `0` | `151` (`60.4%`) | `5` |
| `60` | `142` | `1` | `143` (`57.2%`) | `13` |
| `120` | `127` | `2` | `129` (`51.6%`) | `27` |
| `300` | `47` | `0` | `47` (`18.8%`) | `109` |

### Task 2 — Triggering Metric Classification (Verified Types vs Assumptions)
Inspecting monotonicity up to `t_det` across the `156` early alerts disproves the assumption that `node-memory-active-bytes` is a monotonic cumulative counter:
- `node-memory-active-bytes` (`93` triggers): **`89/93` have decreases** (`4/93` non-decreasing) → **fluctuating gauge**, not a cumulative counter.
- `istio-latency-99` (`56/56` have decreases), `latency` (`54/55` have decreases), `cpu` (`48/48` have decreases), `latency-90` (`45/45` have decreases).
- **Finding:** Early alerts are driven by normal pre-fault variance, transient spikes, and regime shifts under `consecutive_steps=1` and `z_threshold=6.0`, rather than unexcluded cumulative counters.

### Task 3 — Recheck of Five Non-Finite Timestamp Incidents
All five incidents (`online_boutique_2166f1faba27`, `online_boutique_8e9d7c37b897`, `online_boutique_265e5f4b473d`, `sock_shop_a8c5777a5f1d`, `sock_shop_dce8dda1f2f0`) contain trailing `NaN` rows (`8`, `262`, `14`, `74`, `114` rows). Using **finite** `event_time` values only:
- **Duplicate finite timestamps:** `0` across all 5 incidents.
- **Finite sampling interval (`dt`):** `min = median = max = 1.0s` in all 5 incidents.
- **Injection-time membership:** `inject_time` is strictly inside `[t_fin_min, t_fin_max]` for all `5/5` incidents (`pre_inject`: `360.0s` or `2100.0s`; `post_inject`: `246.0s` to `2092.0s`).

### Task 4 — Detector Prefix Invariance (Complete vs Truncated Telemetry)
- **Real RE1 incidents (`10` tested: 4 early, 4 post-inject, 2 with `NaN` timestamps):** `10/10` (`100%`) returned identical `t_det` when truncated to `event_time <= t_det`.
- **Synthetic edge cases (`4/4` passed):** short series (`<= min_baseline_points`) returns `None`; constant series returns `None`; spike at `t=150` detected at `>= 150`; series truncated before `150` returns `None`.

### Task 5 — Scenario-Grouped Split Feasibility
- Grouping the `250` incidents into `50` `(system_id, root_cause_service, fault_family)` scenarios (`5` runs each) and stratifying by `(system_id, fault_family)` yields a clean `30 / 10 / 10` scenario split (`150` train / `50` val / `50` test incidents) with **`0` train–test and `0` val–test scenario overlap**, balanced across both systems (`25` OB / `25` SS in test) and all 5 fault families (`10` each in test).
- **Limitation & Scope Note:** Incident-level splitting (`split_incidents_stratified`) is not necessarily "leakage" if the research question is within-scenario repeatability, whereas scenario-grouped splitting tests unseen `(service, fault_family)` generalization. Both should be reported distinctly.

### Task 6 — Missed-Alert Handling & Simulated Ingestion-Delay Consistency
- All `3` missed alerts (`online_boutique_37a1111781da`, `online_boutique_a459a5cd34aa`, `online_boutique_a9df77ea07ad`) are `online_boutique` `loss` faults in `train`. Fallback `iloc[min(30, len-1)]` (`run_pilot.py#L95`) places the anchor at `-330.0s` before `inject_time`, while `iloc[min(120, len-1)]` (`replay_cli.py#L45`) places it at `-240.0s`.
- `detect_causal_alert_onset` has no `simulated_ingestion_delay` parameter, creating an inconsistency with `CausalTelemetryGate.slice_prefix` whenever `simulated_ingestion_delay > 0`.

### Task 7–9 — Per-Incident Policy Outcomes & Strict JSON
- Exported `140` per-incident rows (`70` test incidents × `2` baselines) to [RCA-01.2B_policy_outcomes.csv](../../artifacts/audits/RCA-01.2B_policy_outcomes.csv).
- Verified strict JSON output (`allow_nan=False`) in [RCA-01.2B_evidence.json](../../artifacts/audits/RCA-01.2B_evidence.json).

---

## 2. Explicit Closure Conclusions

- **Audit Completeness:** **COMPLETE.** All RCA-01.1 static/runtime findings and RCA-01.2 dataset, detector, and leakage checks are reproducibly verified via [run_rca_01_2b_verification.py](../../scripts/audits/run_rca_01_2b_verification.py).
- **Dataset Validity:** **VALID (with minor hygiene remediation needed).** `RE1-OB` and `RE1-SS` checksums, labels, and finite sampling intervals (`1.0s`) are valid; `5` incidents have trailing `NaN` timestamps that must be filtered on load (`D-01`).
- **Detector Validity:** **INVALID for current causal Plan A/B/C claims.** `62.4%` pre-injection false alarms (`156/250`) cause `51.6%`–`61.2%` of `10s–120s` horizons to finish before fault injection (`A-01`).
- **Split Integrity:** **INCIDENT-DISJOINT, SCENARIO-OVERLAPPING.** No `case_id` leakage exists, but `36/50` scenarios overlap between `train` and `test`; scenario-grouped splitting (`30/10/10`) is feasible and recommended alongside incident-level and LOSO splits (`D-02`).
- **Remaining Implementation Defects:** Confirmed defects from RCA-01.1 (`F-01`..`F-07`) and RCA-01.2 (`D-01`, `D-02`, `A-01`, `A-02`, `L-01`) remain unpatched in production code by audit constraint.
- **Audit Closure Decision:** **RCA-01.2 is CLOSED as an audit.** W3–4 and W5–6 research gates remain **NOT PASS**. All remediations are transferred to **RCA-02 through RCA-06** (and previously inspected RE1 test incidents must not be treated as untouched confirmatory evidence).
