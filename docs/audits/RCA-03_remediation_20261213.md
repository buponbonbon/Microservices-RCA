# RCA-03 — Top-1 calibration and confidence lifecycle (2026-12-13)

Status: CORE IMPLEMENTED / INDEPENDENT TESTS PENDING / INTEGRATION OPEN.
Base: RCA-02 commit 0a7dce64d774374a6ac8bea635cdd9dd0a04d9c5. RCA-02 run 49069231763 reported success for all steps; detailed log retrieval returned HTTP 404, exact counts not yet verified. Scientific gates HOLD.

## Delivered
- F-02: fitted logistic calibration target is top-1 ranking correctness derived from labels, not top-3. Only unique positive evidence enters fitting/reliability; no silent prior on insufficient data. Minimum 10 eligible incident IDs is a technical guard, not statistical adequacy. Equal incident weight across repeated observations. Descriptive observation-level Brier/ECE, equal-width bins, missing/eligible counts explicit; not committed success or independent window inference.
- Disjoint fit/threshold/test membership, scenario groups within system, strict LOSO boundary. No threshold or test examples in fitting. Threshold selection consumes complete declared threshold cohort including NO_ALERT, maximizes empirical coverage subject to supplied predeclared risk cap, returns null if no feasible policy. No test-set threshold tuning.
- R-02: safe numeric JSON coefficients, schema, target, backend, dataset, config and full split/context digest, observed and eligible fit IDs, no pickle. Reject incompatible/malformed artifact; CLI artifact checker fails closed. Artifact metadata is not cryptographic proof of correct upstream fitting; evidence must link actual runs.
- Synthetic fixtures verify fit, round-trip, errors, leakage, reliability and threshold selection. Independent GitHub Actions captures targeted/full test evidence.

## Pending integration (not closed)
The legacy ConfidenceCalibrator, replay_cli.py and run_pilot.py are not approved scientific entrypoints. This package adds a new Top1Calibrator and artifact validation CLI, not a corrected real-data replay. RCA-04 must provide valid causal alert/deadline semantics. RCA-06 must wire audited split/context construction, correct real-data ranking generation, fitted artifact validation and identical frozen policy parameters in runner and CLI; real replay smoke, missing/no-alert ledger, threshold artifact persistence, test risk-coverage and end-to-end checks remain required. Do not run historical pilot or claim actual calibration quality from synthetic fixtures. Do not mark RCA-03 fully closed until integration and real-data verification.

No new survey, human annotation, paid resource, RE2/RE3 or scientific approval. Preserve historical files; main and original branches remain untouched. Local inventory content still unavailable.
