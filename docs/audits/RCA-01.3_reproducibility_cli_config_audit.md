# RCA-01.3 — Reproducibility, CLI, Configuration and Test Coverage Audit

Date: 2026-11-29
Pinned source: `b46df2cf24376e2a12bab3151ac218b090ca5263`
Status: **STATIC AND ARTIFACT AUDIT COMPLETE — RUNTIME SMOKE PENDING**.
Scientific gate: **HOLD**. No production code changes. No pilot rerun or new data download.

## Method and evidence boundary

Independently inspected pinned GitHub source, configuration, two test modules, pilot and trace artifacts, download manifest, protocol and gate log, and RCA-01.2B script and evidence. Recomputed the 140 policy outcomes and parsed the JSON artifacts using a strict parser. Ran a small Python reproduction of transcribed parser/aggregation and RNG split behavior in cloud Python 3.13.5; this is not execution of the entire checked-out repository. Cloud GitHub access via connector works, but direct Git DNS failed and archive download was unavailable. No access to local raw RE1 data or Windows virtualenv. The prior 7/7 test result is reported in RCA-01.2, not independently rerun here. The accompanying diagnostic script is authored for repeatable verification in a checkout; its complete execution is pending. Findings are supported by code and/or committed artifacts, not by claimed unperformed smoke tests.

## Independent artifact verification

| Metric | NSigma | RobustMAD |
|---|---:|---:|
| Test IDs | 70 | 70 |
| STOP | 51 | 56 |
| Old ranking correct | 31 | 25 |
| Correct STOP | 24 | 20 |
| Fixed correct | 29 | 22 |
| STOP strictly before injection | 9 | 12 |
| STOP/label semantic mismatches | 0 | 0 |

Both backends use the same 70 IDs. Correct STOP rates are 34.29% and 28.57%; prior non-inferiority claims remain unsupported. The historical RCA-01.2 JSON fails strict parsing; RCA-01.2B passes. The trace has five confidences of 0.2, final ABSTAIN, 4,775 cumulative prefix row-visits vs 1,151 last-prefix rows (4.15x), and 0.11442s summed recorded ranking time. Pilot wall-clock 287.159s and end RSS 717.96 MiB are not peak memory or end-to-end decision latency. No new claims about deployment false alarm rates.

## Findings

### R-01 — HIGH (confirmed_static)

- Source: `configs/default_pilot.yaml:1-16`, `scripts/run_pilot.py:34-45,48-61,136,146,164-165,191`, `scripts/replay_cli.py:19-53`
- Expected/actual and evidence: Neither runner loads YAML; YAML bootstrap_resamples=1000 but pilot uses 500. Seed, ratios, horizons, delay and policy/detector parameters are hardcoded; CLI uses different defaults.
- Scientific impact: Changing YAML does not reliably change the experiment; protocol-to-result configuration is ambiguous.
- Remediation: Use one validated effective configuration for pilot and CLI, serialize it and its hash, expose explicit overrides.
- Acceptance: A synthetic smoke test changes YAML and verifies actual horizons, resampling and parameters in output; invalid values fail clearly.
- Proposed owner: RCA-06

### R-02 — HIGH (confirmed_static_and_artifact)

- Source: `scripts/replay_cli.py:48-53`, `src/policies/decision_policy.py:49-82,118-150`, `artifacts/traces/online_boutique_5763527ffb4f_trace.json`
- Expected/actual and evidence: CLI instantiates an unfitted calibrator with default 0.2 prior; no fit/load call. Default theta=0.60; committed trace has five 0.2 confidences and final ABSTAIN. CLI defaults min_margin=0, stability_steps=1, pilot uses 0.2 and 2.
- Scientific impact: CLI default cannot STOP and is not a reproducible demonstration of the pilot policy or calibrated confidence.
- Remediation: Persist validated fitted calibration parameters and target, bind to backend/config/dataset/split hashes; explicitly reject missing/incompatible artifact or label uncalibrated diagnostic mode.
- Acceptance: Synthetic CLI smoke tests cover fitted/unfitted, mismatch, missing artifact and matching pilot/CLI outcomes under identical inputs.
- Proposed owner: RCA-03/RCA-06

### R-03 — HIGH (confirmed_static_and_artifact)

- Source: `scripts/run_pilot.py:34-207`, `artifacts/pilots/pilot_rcaeval_re1.json`, `src/data/rcaeval_adapter.py:158-184`, `scripts/download_rcaeval_sample.py:26-77`
- Expected/actual and evidence: Pilot output lacks effective config, seed, split IDs, source commit, dependency versions, input archive/extracted-file linkage, calibration provenance and per-incident results. Split RNG applies to input order, not canonical ID order; order-sensitivity demonstrated with synthetic same-ID lists.
- Scientific impact: Historical output cannot independently establish which inputs and software produced the metrics or reliably reproduce split identities.
- Remediation: Versioned run manifest, sorted canonical IDs and full disjoint split manifest; record archive hashes plus extraction inventory, software versions, source commit and dirty state, config, calibration and failure ledger.
- Acceptance: Two same-config runs reproduce split IDs and deterministic non-timing metrics; reordered inputs do not change declared split; manifests identify all inputs.
- Proposed owner: RCA-05/RCA-06

### R-04 — HIGH (confirmed_static_and_artifact)

- Source: `scripts/run_pilot.py:117-166,173-201`, `src/policies/decision_policy.py:138-207`, `artifacts/traces/online_boutique_5763527ffb4f_trace.json`
- Expected/actual and evidence: All causal and oracle rankings are precomputed before policy decisions. Pilot reports observation horizon as latency and end RSS (717.96 MiB) as memory; trace has 4775 cumulative prefix row-visits versus 1151 last-prefix rows and sum ranking compute 0.11442s. Cumulative rank time excludes slicing, detector, policy overhead, and precomputed post-STOP work.
- Scientific impact: Observation-time saving is not end-to-end latency or measured online compute saving; end RSS is not peak RAM.
- Remediation: Separate observation, detector, slicing, ranking, policy and simulated delay without double-counting; instrument lazy policy or label offline simulation; measure cumulative row-visits, unique rows, bytes and peak RSS using explicit sampling.
- Acceptance: Synthetic early STOP performs no later ranking in streaming mode; resource fields and definitions match actual executed work; report peak sampling method and overhead.
- Proposed owner: RCA-02/RCA-06

### R-05 — HIGH (confirmed_static)

- Source: `scripts/run_pilot.py:180-201`, `scripts/replay_cli.py:23-31,45,56-72`, `scripts/download_rcaeval_sample.py:50-77`
- Expected/actual and evidence: Pilot silently skips missing suite directories if another exists; only logs first 10 case failures. Download script trusts any nonempty extracted directory after archive verification. CLI discards loader failure ledger and writes fixed case-ID filenames; output paths can overwrite earlier artifacts; negative index and invalid theta lack explicit input validation.
- Scientific impact: Partial cohort or stale extraction may look like a valid run; historical results can be overwritten; CLI errors and provenance ambiguous.
- Remediation: Require declared suites/cohort or explicit subset mode; full failure ledger, extracted inventory validation; unique run IDs/output paths and no overwrite by default; validate CLI arguments and clearly report missing data.
- Acceptance: Negative index/invalid theta, missing suite, malformed case, incomplete extraction and existing output paths are covered by tests; no silent cohort changes.
- Proposed owner: RCA-05/RCA-06

### R-06 — HIGH (confirmed_static_and_transcribed_snippet_runtime)

- Source: `tests/test_no_leakage.py:13-27,64-86`, `src/data/rcaeval_adapter.py:49-57`, `src/baselines/ranking.py:26-54`
- Expected/actual and evidence: Synthetic fixture uses svc_a_cpu, svc_a_mem, svc_b_cpu, but parser splits at first underscore: all map to svc, not candidates svc_a/svc_b. Cloud execution of transcribed parser/aggregation bodies with positive scores returned both candidate scores 0.0; alphabetic tie puts svc_a first. Existing test checks equality and top1, not positive separation.
- Scientific impact: Existing future-invariance test can pass vacuously and fails to establish meaningful anomaly ranking. Underscore-containing real service IDs are a schema risk, not proven RE1 failures.
- Remediation: Use schema-aware service mapping and a positive-control fixture; assert positive root score, strict margin, intended candidate identity and sensitivity to past anomaly changes.
- Acceptance: Test fails when all scores are zero or service mapping wrong; passes on nontrivial synthetic anomaly, both backends, and future mutation/truncation.
- Proposed owner: RCA-05

### R-07 — HIGH (confirmed_static)

- Source: `tests/test_no_leakage.py:30-86`, `tests/test_splits_and_metrics.py:38-78`, `src/data/rcaeval_adapter.py:44-46,158-184`, `src/replay/causal_gate.py:27-87`
- Expected/actual and evidence: Seven existing tests lack STOP-only correctness/coverage, real fitted Top-1 calibration, grouped split, finite timestamps, missed alerts, empty/tied ranks, cross-suite namespace, config loading, CLI lifecycle, detector truncation across systems and delay consistency. ID hashes system+raw_name without suite namespace; cross-suite collision risk not measured.
- Scientific impact: 7/7 existing test result is narrow; does not validate the scientific claims or expansion to new suites.
- Remediation: Trace each F/D/A/L/R finding to positive and negative tests; suite-aware IDs and collision checks; scenario-grouped splits and representative multi-system prefix checks.
- Acceptance: Regression matrix covers all listed failure modes with meaningful assertions and independently records test command, interpreter and results.
- Proposed owner: RCA-02/RCA-03/RCA-04/RCA-05/RCA-06

### R-08 — MEDIUM (confirmed_static_and_artifact)

- Source: `scripts/audits/run_rca_01_2b_verification.py:98-112,193-225,228-253,280-301,356-409`, `artifacts/audits/RCA-01.2_evidence.json`, `artifacts/audits/RCA-01.2B_evidence.json`
- Expected/actual and evidence: 2B script provides a useful executable path and strict JSON but hardcodes baseline/split/settings and writes fixed artifact paths. It does not reverify archive checksums or record environment/run provenance, all three pairwise grouped overlaps, or grouped split IDs. Ten real truncation checks all Online Boutique; trigger count is per metric column. Horizon after_inject counts only originally early-alert cohort, not all cases. Historical 01.2 JSON contains NaN.
- Scientific impact: Audit evidence is materially improved but not complete independent runtime reproducibility. The metric monotonicity observation alone does not establish metric type or causal explanation.
- Remediation: Preserve original files; version a strict normalized copy if needed; parameterize output/run metadata; expand representative tests to both systems; explicit denominators and metric-column unit; document metric metadata and ablation.
- Acceptance: Fresh rerun in isolated output directory has strict JSON, matching non-timing outcomes, explicit denominators and no historical overwrite; representative tests logged.
- Proposed owner: RCA-04/RCA-05/RCA-06

### R-09 — MEDIUM (confirmed_static)

- Source: `requirements.txt`, `pyproject.toml:1-39`, `docs/go_no_go.md:38-46`, `docs/experimental_protocol.md:55-61`, `README.md:50-61`
- Expected/actual and evidence: Dependencies are lower bounds only; no lock or environment manifest tied to pilot. Historical gates/protocol still claim W3–4 PASS and non-inferiority despite audit invalidation. README milestone checklist is stale.
- Scientific impact: Version drift and inconsistent project status invite misuse of superseded pilot results.
- Remediation: Lock a reproducible environment or exact manifest, record platform; append superseding HOLD gate with evidence, preserve historical decision, align README/protocol and backlog.
- Acceptance: Pinned environment or lock with install verification; all current status summaries identify original pilot as exploratory/superseded; no scientific PASS before corrected evidence.
- Proposed owner: RCA-01.4/RCA-06

## Test coverage and closure

R-06 is a newly identified meaningful-test defect, not evidence that RE1 candidate labels are actually wrong. R-07 lists missing regression coverage, not a claim that all paths have failed. Existing test functions: four in test_no_leakage.py and three in test_splits_and_metrics.py. RCA-01.2B is closed as an audit; do not reopen a broad audit cycle. R-01 through R-09 overlap earlier F/D/A/L findings; deduplicate in RCA-01.4 rather than counting them as nine independent new implementation bugs.

Reproducibility is **not sufficient for confirmatory evaluation**. Static and committed-artifact audit is delivered; bounded runtime closure remains: use existing .venv, run existing pytest, execute the new diagnostic script in the checkout, and perform one real-data CLI smoke with a fresh output directory. Record failures as findings, not as reasons to rerun the audit. A raw-data 2B rerun is not a mandatory closure requirement unless needed to resolve a material discrepancy. Preserve historical artifacts.

Suggested commands (Windows PowerShell, repository root):

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/audits/check_rca_01_3_artifacts.py
.\.venv\Scripts\python.exe -m scripts.replay_cli --suite RE1-OB --case-index 0 --out-dir artifacts/audits/rca_01_3_local_smoke
```

Before running the final command ensure the new directory does not exist. Record the actual interpreter, package versions, exit status, trace and any blockers separately. Do not amend this cloud evidence; append local verification. RCA-01.4 should supersede the stale W3–4 PASS, maintain W5–6 HOLD, and lock remediation criteria. Do not tune on the inspected RE1 test cohort.
