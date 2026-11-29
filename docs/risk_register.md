# Risk Register

**Last updated:** 2026-11-29

| ID | Category | Risk Description | Likelihood | Impact | Mitigation / Contingency Trigger | Status |
|---|---|---|---|---|---|---|
| **R1** | Novelty | Overlap with BARO (2024), RCAEval (`--length`/`--tdelta`), EASE-RCA (2026), FSE 2026 benchmark, LLM Trajectory study (2026), MRCA, TORAI, MicroIRC, MHP-RCA, Too Many Cooks (ISSRE 2025), and CROC/W-CROC (2026 conformal RCA) | High | Critical | Completed 20-entry `literature_matrix.csv`; narrowed candidate gap to causal prefix replay + sequential STOP/WAIT/ABSTAIN stopping under alert onset (distinct from offline CROC sets and fixed `--length`/`--tdelta`) | Mitigating |
| **R2** | Data / Oracle | Missing `arrival_time` in RCAEval / FSE benchmarks; inability to distinguish ingestion delay from event time | High | High | Inspect raw RCAEval timestamps in Step 3 (`RE1-OB`, `RE1-SS`, `RE2-SS`); bound claims to event-time replay or parameterized delay simulation; drop temporal framing if event timestamps are invalid | Open |
| **R3** | Data / Oracle | Fault-injection labels vs. true causal validity; directory names leak root causes in RCAEval (`re1ob_adservice_cpu_1`) | Medium | High | Audit labels & failure logs in Step 3; strip path/directory names in adapters; verify via automated leakage tests | Mitigating |
| **R4** | Compute / Storage | Limited free disk on `D:` (28.79 GB) and VRAM (RTX 3050 6 GB); FSE 2026 dataset is 12.5 GB compressed | Medium | Medium | Start with RCAEval subset `RE1-OB` (31 MB) + `RE1-SS` (79 MB) + `RE2-SS` (246 MB); keep FSE 2026 full archive deferred; raw data excluded from Git | Active |
| **R5** | Methodological | Window-level leakage or `fault_injection_time` leakage inflating early-RCA scores | Medium | Critical | Enforce `tests/` suite checking zero incident overlap and zero future/oracle data access before every pilot run | Mitigating |
| **R6** | Fallback D | Confirmed high overlap: Zenodo `23645351` (Wang 2026, selective dismissal across projects) + PIT-mutation-only true failures in Zenodo `10531160` | High | High | Documented in W1 audit; deprioritized Plan D behind Plan E if RCA hits No-Go | Audited |
| **R7** | Fallback E | Overlap with MSR 2025 (pre/post-fix tests), FSE 2026 (line proximity), Context-Switching 2026, MADAG 2023 (test selection) | Medium | Medium | Verify live reachability of precomputed GZoltar spectra at `fault-localization.cs.washington.edu` in Step 3 | Open |
| **R8** | Publication | Elsevier ScienceDirect & SCImago block automated GET (`403`); TSE has $220/page overlength charges >12 pages; ACM TOSEM moved to full OA in 2026 | Medium | High | Verified EMSE (`HTTP 200`) subscription APC=0; excluded ACM TOSEM; save dated browser snapshots of SCImago & Elsevier Guide before submission | Mitigating |

## RCA-01.4 active remediation risks (2026-11-29)

| ID | Risk | Impact | Current mitigation / trigger | Status |
|---|---|---|---|---|
| R9 | Decision metric/Top-1 calibration mismatch and invalid NI | Critical | RCA-02/03; F-05 governance, no positive claim until prospective evidence | Open |
| R10 | Pre-injection anchors, missed alerts and time inconsistency | Critical | RCA-04; joint detector quality criterion, no oracle selection, HOLD if unmet | Open |
| R11 | Scenario overlap, ID/mapping issues and vacuous test | High | RCA-05; grouped/LOSO regimes, positive controls, full IDs and hygiene | Open |
| R12 | Hardcoded config, provenance and resource measurements | High | RCA-06; effective config, versioned manifest, CLI and regression checks | Open |
| R13 | Previously inspected RE1 mistaken for untouched test | Critical | Exploratory-only RE1; verify independent compatible cohort and freeze protocol before confirmation | Open |

See [remediation backlog](audits/RCA-01.4_remediation_backlog.md). No risks closed solely because an audit was delivered.
