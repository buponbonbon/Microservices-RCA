# RCA-01.4 — Research Integrity Audit Closure and Remediation Decision

Date: 2026-11-29. Pinned evidence HEAD: `96962018faa673a1f7e2f17448363e0f94760939`.
**Audit CLOSED. Scientific validation HOLD. Implementation remediation OPEN.**
This is a coordination decision, not a final author-approved research Go/No-Go or pre-registration.

## Evidence reviewed

- [RCA-01.1](RCA-01.1_metrics_policy_audit.md): seven F findings, static audit.
- [RCA-01.2](RCA-01.2_detector_data_leakage_audit.md): five D/A/L findings and local rescoring.
- [RCA-01.2B](RCA-01.2B_targeted_verification.md): targeted data, split, causal and per-incident evidence.
- [RCA-01.3](RCA-01.3_reproducibility_cli_config_audit.md): nine R findings, independent source/artifact audit.
- [RCA-01.3 local verification](RCA-01.3_local_runtime_verification.md): reported 7/7 tests in 20.97s, script exit 0 and R-06 reproduced, CLI exit 0 with confidence 0.2 and ABSTAIN; invalid inputs exit 1. Raw smoke trace/log not committed; evidence is the reported local summary, not independent cloud execution.

There are 21 original finding IDs (3 critical, 11 high, 7 medium as recorded); not 21 independent defects. Consolidate into five implementation work packages and F-05 governance. No additional broad audit required. All implementation findings remain open.

## Claim disposition

- **Plan A unconditional Top-1 non-inferiority — NOT_ESTABLISHED_SUPERSEDES_PILOT:** NSigma 24/70 vs 29/70, paired difference -0.0714 CI [-0.1714,+0.0143]; RobustMAD 20/70 vs 22/70, -0.0286 CI [-0.1143,+0.0504]. Both lower bounds below candidate -0.05; detector/calibration still uncorrected.
- **Plan A latency/cost benefit — OBSERVATION_HORIZON_ONLY:** Historical reductions 120.9/142.7s reflect observation horizon, not measured end-to-end latency/cost; trace 4775 cumulative row-visits vs 1151 last prefix.
- **Plan A calibrated reliability — NOT_ESTABLISHED:** Top-3 confidence target vs Top-1 decision; default CLI unfitted prior 0.2.
- **Plan B temporal limit and Plan C oracle anchor bias — CONFOUNDED_EXPLORATORY:** 156/250 first alerts before injection; 151/250 30s windows strictly before injection, including 36/70 test. 9/70 and 12/70 pre-injection STOPs. Do not treat as proof prior work is biased.
- **RE1 dataset readiness — CONDITIONAL:** Checksums/counts 250 and candidate membership verified locally; 472 non-finite timestamp rows in 5 incidents; grouped split feasible but not evaluated.
- **Causal leakage and generalization — PARTIAL_ONLY:** 7/7 tests and sampled invariance pass, but R-06 vacuous ranking test confirmed, 10 real truncation cases only OB, scenario overlap 36/50 train/test; not proof of direct leakage.

## Gate decision

- W3–4 historical PASS is superseded by HOLD. W5–6 HOLD; no expansion/confirmatory run or paper claim based on old results.
- W2 execution demonstrated but reproducibility/Plan E pilot not fully established; review required, not a new scientific pass. W1 novelty/journal verification remains provisional.
- The RE1 cohort has been inspected across audits; even a new split remains exploratory. Before confirmatory evaluation, freeze the estimand, comparator, split/cluster unit, detector operating criteria, calibration protocol and statistical margins using justified development evidence. Independently establish an untouched compatible cohort, verify overlap/provenance, and log author approval. RE2/RE3 are candidates, not automatically independent. No new data download in RCA-02–06 unless separately approved.
- The -0.05 NI, 60s observation reduction, and 0.10 anchor delta are historical pilot-derived candidates, not locked acceptance thresholds. Confirmatory evidence may be negative. No tuning on held-out confirmatory outcomes.
- Pre-injection alert fraction is relative to injection, not production false positive rate; do not assert normality of all pre-injection observations, or metric type from monotonicity.

## Execution order

1. RCA-02 metrics/policy semantics; RCA-05 dataset/IDs and positive-control tests may proceed in parallel if file ownership is disjoint.
2. RCA-03 calibration after RCA-02; RCA-04 detector after RCA-05. Detector development must use a frozen development split and logged settings. A minimal RCA-06 config/logging skeleton may be introduced earlier if needed; avoid concurrent edits to shared policy/runner files.
3. RCA-06 integrates all work and validates the complete pipeline.
4. RCA-07 corrected RE1 exploratory pilot only after all technical gates are verified. Report negative/null results. If detector remains inadequate, HOLD or redesign before proceeding.
5. RCA-08 novelty review and Plan E fallback light pilot (RCA-12) can run independently; RCA-09 stronger baselines, RCA-10 RE2 adapter and RCA-11 held-out experiments require separately approved data/protocol readiness; RCA-13 final decision.

See [remediation backlog](RCA-01.4_remediation_backlog.md) and [machine-readable status](../../artifacts/audits/RCA-01.4_closure_evidence.json).

No code, raw dataset, historical evidence or prior commit is changed in this closure. No new tests or experiments executed. The project may enter remediation, not scientific validation.
