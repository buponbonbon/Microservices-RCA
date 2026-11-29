# RCA-01.4 — Consolidated Remediation Backlog

Baseline: `96962018faa673a1f7e2f17448363e0f94760939`. Status of all implementation packages: OPEN. P0 means required for corrected pilot entry, not that all defects have identical severity. Source IDs retain original severity. Cross-cutting findings are referenced, not counted twice.

## RCA-02 — Decision semantics, metrics and comparators

- Status: OPEN; priority: P0.
- Primary audit IDs: F-01, F-03, F-04, F-06, F-07, R-04.
- Related IDs: F-05, F-02, R-07.
- Dependencies: none.
- Execution: ChatGPT code/design; Antigravity local tests if needed.
- Scope: src/evaluation/metrics.py, src/policies/decision_policy.py, focused tests; runner integration only where necessary; coordinate shared policy API with RCA-03/06.

Acceptance criteria:

1. Separate internal ranking correctness from committed diagnostic success; ABSTAIN and NO_ALERT receive zero unconditional success, no committed ranking, and are excluded from selective denominator; preserve diagnostic rankings for audit. Report coverage, selective accuracy/risk (null at zero coverage), unconditional success, counts, and explicit no-alert/abstain outcomes.
2. Validate input lengths, finite confidence, horizon grid, parameters and no-evidence/tie handling; do not convert absent evidence to a confident STOP. Document deterministic tie treatment; fixed always-stop is a ranking comparator with an explicit no-evidence policy.
3. Implement or specify fixed-window, fixed selective and confidence-only early-stop comparators using identical backends, cohort, horizon and confidence target. Choose thresholds using development data only; report realized coverage, risk–coverage and paired unconditional contrasts; do not force matched test coverage by tuning on test labels.
4. Distinguish observation horizon, decision availability and compute/row-visit semantics; preserve historical offline results and label precomputed mode. Provide regression tests on mixed STOP/ABSTAIN/NO_ALERT, zero coverage, wrong STOP, ties, empty/invalid inputs and identical comparator semantics; final lazy instrumentation belongs to RCA-06.

Required delivery: implementation diff, targeted automated tests, actual commands/results, versioned evidence JSON and short closure report under docs/audits/ and artifacts/audits/. Record all deviations and remaining blockers; do not mark scientific gates PASS.

## RCA-03 — Top-1 calibration and confidence lifecycle

- Status: OPEN; priority: P0.
- Primary audit IDs: F-02, R-02.
- Related IDs: F-03, F-07, R-07, R-01, R-03.
- Dependencies: RCA-02.
- Execution: ChatGPT design/code; Antigravity local verification.
- Scope: ConfidenceCalibrator, serialization contract, CLI/pilot integration; no calibration on test.

Acceptance criteria:

1. Primary confidence is P(top-1 correct | available evidence); distinguish top-3 as secondary if retained; report Top-1 Brier, ECE with documented bins and coverage, risk–coverage; no misleading evaluation of ABSTAIN as committed predictions.
2. Separate fitting/calibration and threshold selection via disjoint development groups or documented cross-fitting. No test labels or target-system data in LOSO fitting unless a separate adaptation regime is declared. Single-class/small-data fallback must be explicit and non-misleading.
3. Persist safe versioned calibration parameters/target/backend/config/split provenance, validate compatibility; CLI refuses absent/incompatible model for calibrated mode or explicitly labels uncalibrated diagnostic mode; identical policy parameters with runner.
4. Synthetic fitted calibration, invalid labels, absent artifact, mismatch, degenerate data and round-trip tests; local real CLI verification after integration.

Required delivery: implementation diff, targeted automated tests, actual commands/results, versioned evidence JSON and short closure report under docs/audits/ and artifacts/audits/. Record all deviations and remaining blockers; do not mark scientific gates PASS.

## RCA-05 — Dataset integrity, candidate mapping, grouped splits and meaningful leakage tests

- Status: OPEN; priority: P0.
- Primary audit IDs: D-01, D-02, R-06, R-07.
- Related IDs: R-03, R-05, R-08, L-01.
- Dependencies: none.
- Execution: Antigravity local dataset checks; ChatGPT design/review.
- Scope: Dataset adapter, candidate mapping, split manifests, test fixtures; development data boundary before detector tuning.

Acceptance criteria:

1. Filter/quarantine non-finite event_time with per-case counts; verify finite order, coverage, labels, duplicates and extraction inventory. Reconcile 250 RE1 cases and the five affected incidents (472 rows), no silent exclusions. Define behavior for nonnumeric telemetry and incomplete prefixes.
2. Use schema-aware service mapping, including underscores, avoiding oracle leakage; assert positive root score and strict separation in both backends on synthetic positive controls, with future mutation/truncation and sensitivity to past anomalies. Verify real candidate membership; do not assume membership alone proves mapping correctness.
3. Include suite/version namespace in ID, preserve historical mapping, reject duplicate IDs, sort canonical IDs before seeded splitting; export full split IDs and all pairwise overlaps. Keep incident-disjoint regime for repeatability and scenario-grouped regime for unseen scenario generalization; verify group split coverage (candidate RE1 150/50/50), LOSO separate and no train/val/test overlap.
4. Test both systems with representative and synthetic edge cases; use grouped/cluster-aware statistical design where scenarios repeat. Previously audited RE1 is exploratory regardless of re-split; no confirmatory claims.

Required delivery: implementation diff, targeted automated tests, actual commands/results, versioned evidence JSON and short closure report under docs/audits/ and artifacts/audits/. Record all deviations and remaining blockers; do not mark scientific gates PASS.

## RCA-04 — Causal detector quality, alert lifecycle and time semantics

- Status: OPEN; priority: P0.
- Primary audit IDs: A-01, A-02, L-01.
- Related IDs: R-07, R-08, F-06.
- Dependencies: RCA-05.
- Execution: Antigravity local experiments; ChatGPT review.
- Scope: Detector and gate, pilot/CLI alert contract, bounded development-only ablation; no RE2/RE3 acquisition.

Acceptance criteria:

1. Reproduce original detector baseline with explicit split and denominators. Use train/validation only for ablation of persistence, thresholds, robust scale, metric filtering, reset/rearm or candidate alert policy. Verify metric types from metadata where possible; do not infer counter/gauge solely from monotonicity.
2. Report pre-injection first-alert fraction as injection-relative proxy, not production false-positive rate; report alert opportunities/exposure, missed detection, timely detection, conditional delay distribution and per-system/family outcomes, with no arbitrary favorable cohort filtering. Justify and freeze a joint operating criterion from development requirements before untouched evaluation; no fixed 10% target asserted as validated.
3. No oracle-based alert selection or artificial fallback at indices 30/120. NO_ALERT must be explicit, with coverage and observation deadline; distinguish first alert, pre-injection alert and causal rearm semantics. Report strictly-before and exactly-at injection separately and pre-injection STOP in offline evaluation.
4. Causal prefix invariance on truncation and future changes, across OB/SS and synthetic boundary cases; detector and gate consistent with event/available time under fixed simulated delay (no double-count), non-finite/empty/constant streams, and confirmation step. No real arrival-time claim.
5. If no defensible detector operating point exists, report FAIL/HOLD and revisit estimand/Plan A/B/C; do not tune test set or invent positive evidence.

Required delivery: implementation diff, targeted automated tests, actual commands/results, versioned evidence JSON and short closure report under docs/audits/ and artifacts/audits/. Record all deviations and remaining blockers; do not mark scientific gates PASS.

## RCA-06 — Reproducible runner, CLI, manifest, resources and regression gate

- Status: OPEN; priority: P0.
- Primary audit IDs: R-01, R-03, R-05, R-08, R-09.
- Related IDs: R-02, R-04, F-06, R-07.
- Dependencies: RCA-02, RCA-03, RCA-04, RCA-05.
- Execution: ChatGPT code/docs; Antigravity local end-to-end smoke.
- Scope: Config loader, runner/CLI, manifests and measurement, environment record; allow minimal validated config/run scaffolding early to support RCA-04 development.

Acceptance criteria:

1. One validated effective config controls suites, seed, split regime, horizons, detector, policy, calibration, metrics and bootstrap; YAML/CLI overrides tested; hash and serialize effective config. Distinguish requested ratios from realized counts and bootstrap unit from resample count.
2. Versioned manifests include Git commit/dirty state, Python/platform/dependency versions or lock, dataset source/hash/extraction inventory, cohort/failure ledger, split IDs, calibration metadata, all per-incident outcomes, seed and config hash. Reject missing required suites unless explicit subset mode; no historical overwrite, strict JSON null for unavailable values.
3. Measure actual peak RSS with method/sampling interval, observation waiting, detector/slicing/ranking/policy computation, unique vs cumulative row visits and bytes with clear definitions; lazy online mode must not rank later horizons after STOP, or label offline simulation separately. No double-counted delay. Same cohort for all compared policies.
4. CLI error handling, missing artifact, invalid index/threshold, provenance and output paths; script and manifest smoke tests. Reproducibility of non-timing metrics and IDs across identical runs; artifact script strict JSON/denominators; preserve historical artifacts and document older NaN.
5. Regression matrix covering all F/D/A/L/R findings; independent local pytest and smoke with actual commands/outputs. All P0 implementation tests pass or gate stays HOLD. No requirement to fabricate positive research signal.

Required delivery: implementation diff, targeted automated tests, actual commands/results, versioned evidence JSON and short closure report under docs/audits/ and artifacts/audits/. Record all deviations and remaining blockers; do not mark scientific gates PASS.

## F-05 — Scientific governance (RCA-01.4 / RCA-07 / RCA-13)

The historical W3–4 PASS and Plan A NI claim are superseded now. The substantive inference finding remains OPEN until a justified pre-specified margin, correct estimand and independent confirmatory cohort support valid inference. Corrected RE1 is exploratory only. Final scientific direction requires novelty and venue verification and author approval.

## Integration checkpoint (before RCA-07)

All RCA-02–06 acceptance criteria are checked with linked tests and explicit status. No hidden metric/anchor/cohort changes, no future/oracle information entering operational features, no uncalibrated confidence presented as fitted, no silent data drops, no overwritten historical results. Freeze effective config and split manifests. The detector development criterion must be justified and met or the causal experiment remains HOLD. Independent local execution is required for real-data paths. A technical PASS permits only a corrected exploratory pilot, not W5–6 scientific PASS.
