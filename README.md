# Microservices-RCA

**Current decision:** [MM12-P0 recovered audit](docs/research/MM12_P0_AUDIT_REPORT.md). RCA100 supports a controlled missingness pilot only. MM10 NO-GO remains in effect.

An empirical research framework for reliable and time-aware root cause analysis (RCA) in microservice systems, focusing on telemetry availability, diagnostic reliability, and reproducible evaluation.

## Research Overview

This repository implements the structured research plan documented in [docs/research_decision.md](docs/research_decision.md):

- **Primary Direction (Plan A — Time-Aware & Reliable RCA):** Sequential diagnostic decision policies (`STOP` / `WAIT` / `ABSTAIN`) operating strictly on causal telemetry prefixes available up to decision time $t$, evaluating accuracy–latency–coverage trade-offs and calibrated risk on held-out incidents/systems.
- **Internal Fallback 1 (Plan B — Limits of Early RCA):** Empirical investigation of accuracy–observation horizon curves and paired modality contributions across fault families and systems.
- **Internal Fallback 2 (Plan C — Temporal Evaluation Bias Audit):** Controlled isolation of deployment-like vs. oracle/hindsight assumptions (alert onset vs. fault injection onset, causal prefixes vs. full-incident records, missingness/delay, cross-system split).
- **Independent Contingency Audit (W1–W2, ~20% effort):**
  - **Plan D:** Flaky Failure Triage (CI failure log classification & selective deferral audit).
  - **Plan E:** Budget-Aware Software Fault Localization (SBFL ranking stability under test execution budgets).

**Target Quality & Cost Constraints:**
- Target venues: SJR Q1 (Software category, 3 consecutive years) with APC = 0 via subscription / no-fee publication path (see [docs/journal_verification.md](docs/journal_verification.md)).
- Compute budget: CPU / single RTX 3050 (6 GB VRAM), no paid external APIs, no human surveys or large-scale manual annotation.
- Hard Go/No-Go gate by end of Week 6 (see [docs/go_no_go.md](docs/go_no_go.md)).

## Repository Structure

```text
Microservices-RCA/
  README.md
  LICENSE
  .gitignore
  pyproject.toml
  requirements.txt
  docs/
    research_decision.md       # Master decision & contingency report
    literature_matrix.csv      # Claim-by-claim prior art & novelty overlap audit
    benchmark_audit.md         # Dataset, oracle, timestamp & license audit
    journal_verification.md    # SJR Q1 (Software) & APC=0 verification log
    experimental_protocol.md   # Shared data contract, metrics, stats & pre-registration
    risk_register.md           # Technical, novelty & resource risk tracker
    go_no_go.md                # Weekly milestones & hard kill-criteria log
  configs/                     # Experiment configurations
  src/
    data/                      # Dataset adapters, schema validation, incident splitting
    replay/                    # Timestamp-aware causal data gate & alert anchors
    baselines/                 # Uniform ranking contract & reproducible RCA wrappers
    policies/                  # Fixed-window, threshold & sequential STOP/WAIT/ABSTAIN
    evaluation/                # Paired metrics, calibration, latency & bootstrap CIs
  tests/                       # Automated tests (no future data, no oracle leakage, splits, metrics)
  scripts/                     # CLI & reproducible pipeline entrypoints
  data/README.md               # Download & checksum instructions (raw data excluded from git)
  artifacts/                   # Small manifests, audit logs & verified summary tables
```

## Core Scientific & Reproducibility Rules

1. **Incident-level independence:** Each failure incident (`case_id`) is the unit of split and statistical inference; windows from the same incident never cross train/validation/test boundaries.
2. **Strict causal replay (`no-future-data`):** Features at decision time $t$ only read telemetry with `available_time <= t`. Oracle metadata (`fault_injection_time`, scenario names, file paths, labels) never enter features.
3. **Transparent reporting:** Every experiment generates a deterministic manifest (dataset version/checksum, cohort size, failed/skipped cases, hyperparameters, resource metrics, and paired 95% bootstrap CIs). Negative and null results are logged faithfully.
4. **No raw data in Git:** Large telemetry datasets stay in `data/raw/` (gitignored) and are verified via manifests/checksums.

## Historical Milestone Status

**Historical decision (2026-11-29):** RCA-01 research integrity audit CLOSED; RCA-02–06 remediation OPEN. W3–4 and W5–6 HOLD. The historical RE1 pilot is exploratory and its positive claims are superseded. See [audit closure](docs/audits/RCA-01.4_audit_closure.md), [remediation backlog](docs/audits/RCA-01.4_remediation_backlog.md) and [current gate log](docs/go_no_go.md). The checklist below tracks original milestones, not scientific approval.

- [x] **Step 1:** Initialize repository structure, documentation templates, and data hygiene rules.
- [x] **Step 2 (W1):** Literature & novelty matrix (20 works), journal SJR/APC verification, and benchmark metadata audit.
- [ ] **Step 3 (W1–W2):** Download & verify RCAEval sample subset + light audit of Plan D/E artifacts.
- [ ] **Step 4 (W2–W3):** Implement data adapters, causal replay gate, CPU-friendly baselines, and policies.
- [ ] **Step 5 (W3):** Run automated leakage, split, and metric tests.
- [ ] **Step 6 (W3–W4):** Execute transparent pilot experiments (Plans A/B/C) with uncertainty estimates.
- [ ] **Step 7 (W5–W6):** Build CLI incident replay artifact and finalize Go/No-Go decision memo.
