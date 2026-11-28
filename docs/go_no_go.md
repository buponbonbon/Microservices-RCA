# Go / No-Go Gate Criteria & Decision Log

**Hard Decision Deadline:** End of Week 6  
**Current Phase:** Initialization -> Week 1 Audits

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
- **Proceed with Plan A** iff Plan A improves accuracy, OR maintains non-inferior accuracy within pre-specified margin while improving latency/cost, OR meaningfully improves the risk–coverage trade-off across held-out incidents/systems, AND differentiates cleanly from BARO / EASE-RCA / FSE 2026.
- **Pivot to Plan B** iff Plan A yields no reliable gain, BUT Plan B uncovers a generalizable, reproducible, non-trivial temporal evidence limit or actionable equivalence finding distinct from prior art.
- **Pivot to Plan C** iff Plans A & B fail, BUT paired causal audit proves or rules out a significant temporal evaluation bias across a clearly defined estimand, distinct from BARO and FSE 2026.
- **Hard No-Go RCA (Pivot to D or E)** iff all of A/B/C fail novelty, oracle validity, or signal criteria. Do not salvage via post-hoc rewriting.

---

## Transparent Gate Log

| Gate | Date | Decision | Evidence / Artifact Reference | Notes |
|---|---|---|---|---|
| Setup | 2026-11-28 | `IN PROGRESS` | Repository scaffolding | Initial structure & documentation created |
| W1 | — | `OPEN` | — | Pending literature, journal, and benchmark audits |
| W2 | — | `OPEN` | — | Pending baseline run & D/E audit |
| W3–4 | — | `OPEN` | — | Pending leakage tests & pilot A/B/C |
| W5–6 | — | `OPEN` | — | Pending hard Go/No-Go memo |
