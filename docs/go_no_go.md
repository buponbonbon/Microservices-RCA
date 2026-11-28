# Go / No-Go Gate Criteria & Decision Log

**Hard Decision Deadline:** End of Week 6  
**Current Phase:** Step 2 Complete (Literature, Journal & Metadata Audit) -> Step 3 (Benchmark Sample Acquisition & Schema Audit)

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
| W1 (Part B: Data Sample) | — | `IN PROGRESS` | [benchmark_audit.md](benchmark_audit.md) | Next: download `RE1-OB`/`RE1-SS`/`RE2-SS`, verify MD5, audit timestamps & labels |
| W2 | — | `OPEN` | — | Pending baseline execution & Plan E spectra reachability check |
| W3–4 | — | `OPEN` | — | Pending automated tests & pilot runs A/B/C |
| W5–6 | — | `OPEN` | — | Pending hard Go/No-Go decision memo |
