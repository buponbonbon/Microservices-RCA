# Go / No-Go Gate Criteria & Decision Log

**Hard Decision Deadline:** End of Week 6  
**Current Phase:** RCA-01 audit CLOSED; RCA-02–06 remediation OPEN. W3–4 and W5–6 **HOLD** (see superseding log below).

---

## Gate Definitions

### Week 1 Gate — Novelty, Journal & Data Readiness
- **Pass criteria:**
  - `docs/literature_matrix.csv` covers 10–15 closest prior works with verified DOIs/URLs and evidence-backed overlap scores.
  - At least one target journal verified for 3 consecutive years SJR Q1 (`Software`) and APC = 0 route.
  - Benchmark sample downloaded, checksum verified, timestamps and root-cause labels audited.
- **Kill trigger:** All candidate claims for A/B/C are fully preempted with overlap = 10/10, OR telemetry lacks valid timestamps/labels.

### Week 2 Gate — Baseline Reproducibility & Light D/E Audit
- **Pass criteria:**
  - At least one reproducible RCA baseline executes end-to-end on the verified subset with deterministic manifest and resource logs.
  - Light pilot/audit of Plan D and Plan E artifacts confirms whether either fallback is viable if needed.
- **Kill trigger:** Baseline cannot reproduce benchmark rankings or data oracle fails validation checks.

### Week 3–4 Gate — Causal Replay Integrity & Pilot Signal
- **Pass criteria:**
  - All `tests/` (no future data, no oracle leakage, incident-level split, metric unit tests) pass 100%.
  - Pilot runs produce paired metrics and 95% incident-level bootstrap CIs across Plans A, B, and C, yielding variance estimates for margin pre-registration.

### Week 5–6 Hard Go/No-Go Gate
- **Proceed with Plan A** iff Plan A improves accuracy, OR maintains non-inferior accuracy within pre-specified margin while improving latency/cost, OR meaningfully improves the risk–coverage trade-off across held-out incidents/systems, AND differentiates cleanly from BARO / EASE-RCA / FSE 2026 / CROC.
- **Pivot to Plan B** iff Plan A yields no reliable gain, BUT Plan B uncovers a generalizable, reproducible, non-trivial temporal evidence limit or actionable equivalence finding distinct from prior art (`Too Many Cooks` ISSRE 2025, `FSE 2026`).
- **Pivot to Plan C** iff Plans A & B fail, BUT paired causal audit proves or rules out a significant temporal evaluation bias across a clearly defined estimand, distinct from BARO (`--tdelta`) and FSE 2026.
- **Hard No-Go RCA (Pivot to D or E)** iff all of A/B/C fail novelty, oracle validity, or signal criteria. Do not salvage via post-hoc rewriting. Note: after W1 audit, **Plan E** is prioritized ahead of Plan D due to Plan D's PIT-mutation oracle and 2026 selective-dismissal overlap (`Zenodo 23645351`).

---

## Transparent Gate Log

| Gate | Date | Decision | Evidence / Artifact Reference | Notes |
|---|---|---|---|---|
| Setup | 2026-11-28 | `DONE` | [README.md](../README.md), [experimental_protocol.md](experimental_protocol.md) | Repository scaffolding & anti-leakage rules created |
| W1 (Part A: Lit & Venue) | 2026-11-28 | `PASS (Provisional)` | [literature_matrix.csv](literature_matrix.csv), [journal_verification.md](journal_verification.md) | 20 works audited; EMSE verified APC=0 (`HTTP 200`); candidate gap narrowed to causal prefix replay + sequential STOP/WAIT/ABSTAIN calibration (differentiated from BARO/RCAEval/CROC/EASE-RCA/Too Many Cooks) |
| W1 (Part B: Data Sample) | 2026-11-28 | `PASS` | [rcaeval_sample_download.json](../artifacts/manifests/rcaeval_sample_download.json), [benchmark_audit.md](benchmark_audit.md) | `RE1-OB` (30.97 MB, 125 cases) & `RE1-SS` (79.09 MB, 125 cases) MD5-verified; schema audited (`time` + service metrics, `inject_time.txt` isolated, `time.1` stripped) |
| W2 | 2026-11-28 | `PASS` | [pilot_rcaeval_re1.json](../artifacts/pilots/pilot_rcaeval_re1.json), [extra_audit_details.json](../artifacts/manifests/extra_audit_details.json) | `nsigma` & `robust_mad` reproduced end-to-end (`250` cases, `0` failed, CPU `287.2s`, `718 MB` RAM); Plan E (`bitbucket.org/rjust/fault-localization-data` + `fault-localization.cs.washington.edu` `HTTP 200`) confirmed reachable as backup |
| W3–4 | 2026-11-28 | `PASS` | [test_no_leakage.py](../tests/test_no_leakage.py), [pilot_rcaeval_re1.json](../artifacts/pilots/pilot_rcaeval_re1.json), [online_boutique_5763527ffb4f_trace.json](../artifacts/traces/online_boutique_5763527ffb4f_trace.json) | `7/7` anti-leakage & policy tests pass; Plan A seq policy cuts latency by `-120.9s` (`nsigma`) / `-142.7s` (`robust_mad`) while maintaining AC@1 (`+0.029` / `+0.043`); Plan C detects `+0.386..+0.443` oracle-anchor bias at `30s` |
| W5–6 | — | `OPEN` | — | Next: expand to `RE2-SS` multi-modality, run LOSO + cost sensitivity, issue final Go/No-Go memo |

## Superseding decision — 2026-11-29 (RCA-01.4)

The rows above are historical, not current approvals. [Audit closure](audits/RCA-01.4_audit_closure.md) and [remediation backlog](audits/RCA-01.4_remediation_backlog.md) govern current work.

| Gate | Current decision | Rationale |
|---|---|---|
| W1 | `PROVISIONAL / REVIEW REQUIRED` | Full novelty/venue evidence not locked; RE1 dataset sample usable with hygiene remediation. |
| W2 | `EXECUTED / REVIEW REQUIRED` | Original baseline execution evidenced, but deterministic provenance and independent fallback pilot readiness not established. |
| W3–4 | `HOLD` (supersedes historical PASS) | ABSTAIN credit invalidated NI, detector anchor confounding, narrow tests and reproducibility defects. |
| W5–6 | `HOLD` | RCA-02–06 remediation and RCA-07 corrected exploratory pilot pending; untouched confirmatory evidence and prospective protocol required before final decision. |

No automatic expansion to RE2/RE3. Historical candidate margins are not approved confirmatory thresholds. Author approval and novelty verification remain required for final Go/No-Go.


## RCA-08 decision recommendation — 2026-12-14

See [final scientific decision](audits/RCA-08_final_scientific_decision_20261214.md). This supersedes the research-branch investment recommendation, not main history or an author signature.

| Item | Disposition |
|---|---|
| RCA-08 decision review | COMPLETE |
| Plan A | NO-GO for current research investment; no validated policy benefit |
| Plan B | NO-GO with existing evidence; no demonstrated distinct actionable limit/equivalence |
| Plan C/C+ | NO-GO for current generalized-Q1 claim; confirmation screen 1/3, inconclusive |
| RCA-06/07 and RCA-09–11 | STOP/DEFER under current direction; not completed or passed |
| Plan E / RCA-12 light pilot | Priority conditional feasibility, not approved full study |
| Plan D | Secondary fallback |
| Formal owner ratification / historical RCA-13 | Not recorded |
| Journal-level scientific gate | HOLD |

No new RCA tuning, cohort expansion, result selection or publication claim. Preserve all existing artifacts and the sealed original OB/SS test. The Plan E fallback requires a new scoped novelty and data feasibility gate; failure is a valid outcome. No merge to main or repository creation implied.


## RCA-12 / RCA-13 decision review — 2026-12-14

- [Plan E pilot closure](audits/RCA-12_result_closure_20261214.md): technical COMPLETE; 24/24 Lang bugs, 4/4 synthetic tests; strict stability observable in only 32/2400 random consecutive comparisons, actual early stop 8/480 runs on one bug, no stable-wrong or unstable observations. NO-GO for current strict-stability research investment; inconclusive hypothesis, not refutation.
- [Plan D fallback and portfolio review](audits/RCA-13_plan_d_fallback_and_portfolio_decision_20261214.md): desk review COMPLETE; original real-regression selective triage NO-GO for investment on current evidence; alternative operational validation-outcome framing HOLD pending distinct claim and data validation. No D experiment performed.
- A/B/C+ disposition unchanged; no remaining original option meets scientific gate. Stop automatic fallback expansion. Recommend fresh oracle-first topic selection before new implementation.
- Scientific gate HOLD, formal owner ratification not recorded, main untouched. No original RCA test access or new cohort, no new repository.


## PORT-01 consolidated recommendation — 2026-12-14

See [portfolio final decision](audits/PORT-01_final_portfolio_decision_20261214.md) and [verified artifact inventory](../artifacts/manifests/PORT-01_artifact_inventory_20261214.md).

PORT-01 COMPLETE for consolidation and current artifact preservation. Plan A/B/C+/D/E and OR-01–05: STOP further investment under current proposed Q1 designs; OR-03 controlled diagnostic PASS remains valid in its selected scope; C+ confirmation did not meet the frozen screen. OR-04 read-only reanalysis reproduced identical JSON. All 19 currently listed Actions artifacts verified and bundled privately, including failed attempts. Scientific gate HOLD; no Q1-ready topic established, no new topic approved, no formal owner ratification, no main merge. No automatic OR-06, renewed RCA experiment, or forced manuscript combining unrelated units. Retain existing Q1/APC=0 goal unless owner explicitly changes it.
