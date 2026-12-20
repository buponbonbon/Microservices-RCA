# RCA-05 — Dataset integrity, service mapping and split remediation

Date 2026-11-29. The `work/rca-05` branch starts from the synchronized audit closure `d022ae550f8d9539260e48ece53c5c61d1729ef6`. The execution evidence identifies implementation commit `52f2002057f0650fbfde0ac4d0eda29fcfd09b97`. Existing local smoke traces were preserved as untracked files.

**RCA-05 technical acceptance verified. Scientific validation remains HOLD. Previously inspected RE1 remains exploratory under every split.** [RCA-01.4 audit closure](RCA-01.4_audit_closure.md) · [RCA-01.4 remediation backlog](RCA-01.4_remediation_backlog.md)

## Acceptance criteria

| Finding | Status | Verified result |
| --- | --- | --- |
| D-01 and related R-05 | Verified | Both pinned archives matched size and MD5. All 625 extracted files matched archive paths, sizes and CRC-32. All 250 incidents loaded. The 472 removed timestamps reconciled by incident to RCA-01.2B. |
| R-06 | Verified | Both backends mapped underscore-containing services, produced positive scores and strict separation, changed the top service when past anomaly evidence moved, and preserved their rankings after future mutation and truncation. The historical mapper made both controls fail. |
| D-02 and RCA-05 scope of R-07 | Verified | All 250 canonical IDs were unique and linked to historical IDs and labels. Duplicate IDs were rejected. Incident, grouped and both LOSO partitions were reproducible after reversing the input. |
| Representative RE1 verification | Verified | Candidate sets matched the pinned headers and contained the labeled service in all 250 cases. Four real cases, two per system, exercised both backends through the delayed causal gate. |

## Dataset and candidate mapping

| Suite | Verified files | Loaded incidents | Input rows | Removed timestamp rows | Retained rows |
| --- | ---: | ---: | ---: | ---: | ---: |
| RE1-OB | 250 | 125 | 262,751 | 284 | 262,467 |
| RE1-SS | 375 | 125 | 90,125 | 188 | 89,937 |
| Total | 625 | 250 | 352,876 | 472 | 352,404 |

The removed rows were 8, 262 and 14 for `online_boutique_2166f1faba27`, `online_boutique_8e9d7c37b897` and `online_boutique_265e5f4b473d`, and 74 and 114 for `sock_shop_a8c5777a5f1d` and `sock_shop_dce8dda1f2f0`. All retained timestamps were finite and ordered, with zero duplicates. Every injection corresponded to a retained sample and fell strictly inside its incident's coverage. Finite pre-injection coverage ranged from 360 to 2,100 seconds. Post-injection coverage ranged from 246 to 2,100 seconds. [RCA-05 evidence](../../artifacts/audits/RCA-05_evidence.json) · [RCA-01.2B verification](RCA-01.2B_targeted_verification.md)

The adapter records the removed-row count for each case, applies a stable sort and records repeated finite timestamps. It rejects a case through the failure ledger when it has no finite timestamps, a missing injection file, or an invalid or out-of-range injection time. An unsampled injection inside finite coverage has an explicit membership flag. Unrecognized columns are logged and omitted from telemetry. Nonnumeric and infinite metric samples are treated as missing and counted. Rankers preserve zero evidence for incomplete prefixes and score mapped metrics from finite values.

The loader and both rankers share a telemetry-header parser that recognizes simple, container and Istio metric suffixes and preserves the full service identifier. It also recognizes node metrics as telemetry. Host-level node metrics, `PassthroughCluster`, `InboundPassthroughClusterIpv4` and `istio-init` remain available to the detector and are excluded from service candidates. Candidate names come from headers before oracle parsing. Distinct telemetry identifiers remain distinct, including `front` and `front-end`. The resulting lists contained 13–17 entities per Online Boutique incident and 18 per Sock Shop incident. The original and remediated candidate lists can differ where infrastructure entities appeared in legacy rankings.

The canonical ID uses the first 128 bits of SHA-256 over a structured namespace containing the ID scheme, suite, version, system and source incident name. The version for these inputs is `zenodo-14590730`. Old IDs and oracle labels reconciled with all 250 historical diagnostic records. [Historical ID mapping](../../artifacts/audits/RCA-05_case_id_mapping_v1.json) · [RCA-01.2 dataset audit](RCA-01.2_detector_data_leakage_audit.md)

## Split verification

| Regime | Incidents train / val / test | Scenarios train / val / test | Effective incident ratios | Scenario overlap train–val / train–test / val–test |
| --- | --- | --- | --- | --- |
| Incident stratified | 120 / 60 / 70 | 50 / 40 / 40 | 48% / 24% / 28% | 40 / 40 / 30 |
| Scenario grouped | 150 / 50 / 50 | 30 / 10 / 10 | 60% / 20% / 20% | 0 / 0 / 0 |
| LOSO, each of two folds | 100 / 25 / 125 | 20 / 5 / 25 | 40% / 10% / 50% | 0 / 0 / 0 |

Every pair had zero incident overlap. The manifests record seed 42, all split IDs, distributions by system and fault family, and the identities in every pairwise intersection. The grouped split assigns the 50 five-run scenarios as whole units. Each validation and test split has 25 cases from each system and 10 per fault family. LOSO places the held-out system exclusively in test and assigns disjoint development scenarios to train and validation. [Incident manifest](../../artifacts/manifests/RCA-05_RE1_incident_split_v1.json) · [Grouped manifest](../../artifacts/manifests/RCA-05_RE1_grouped_split_v1.json) · [LOSO manifest](../../artifacts/manifests/RCA-05_RE1_loso_split_v1.json)

The incident split measures within-scenario repeatability. Grouped splitting targets unseen-scenario generalization within the two systems, and LOSO targets held-out-system generalization. Future inference on repeated scenarios needs a scenario-clustered analysis plan.

## Execution results

The existing Windows `.venv\Scripts\python.exe` ran Python 3.11.4 with pytest 9.2.0, NumPy 2.4.6 and pandas 3.1.1.

| Run | Exit | Result |
| --- | ---: | --- |
| Pre-change `python -m pytest -q` on the audit closure | 0 | 7 passed in 18.57 s |
| `python -m pytest -q tests/test_rca_05.py` | 0 | 11 passed in 1.87 s |
| `python -m pytest -q` | 0 | 18 passed in 5.50 s |
| Historical first-underscore mapper injected into both rankers in memory | 1 (expected) | Both selected ranking controls failed at the top-service check |
| Full RCA-05 verification | 0 | Inventory, hygiene, mapping, split and real-prefix checks verified |

All five generated JSON files passed strict parsing and the manifest IDs, distributions and overlaps reconciled with the case-level evidence. The three split manifests and ID crosswalk were byte-identical across the two verification runs.

The real cases used one ordinary incident and one timestamp-affected incident from each suite. Each backend processed a 91-row available prefix with a three-second simulated ingestion delay. All eight rankings had a positive top score. Scores, ordering, margins and processed row counts were identical after future values were replaced and after future rows were dropped. These checks measure causal prefix behavior at a fixed telemetry-derived anchor. [Execution logs and case results](../../artifacts/audits/RCA-05_evidence.json) · [RCA-01.3 ranking finding](RCA-01.3_reproducibility_cli_config_audit.md#r-06--high-confirmed_static_and_transcribed_snippet_runtime)

Run from the repository root with a new output directory.

```powershell
.\.venv\Scripts\python.exe -m scripts.audits.run_rca_05_verification --output-dir tmp/rca-05-verify
```

## Integration work

- RCA-04 needs to freeze a development manifest before detector tuning and carry forward the timestamp, no-alert and simulated delay boundaries.
- RCA-06 needs to wire declared suites and versions, inventory validation, the full failure and hygiene ledgers, and explicit split selection into the runner and CLI. Persist the canonical IDs and retain the crosswalk for historical comparisons. The checked-in pilot still calls the incident-level splitter.
- RCA-02 and RCA-03 own decision semantics and calibration. Those findings and the detector findings remain outside this branch's acceptance result.
- Integration review and independent confirmatory data and protocol are pending. The branch is ready for review on the two pinned RE1 suites. Other RCAEval suite schemas remain unverified.
