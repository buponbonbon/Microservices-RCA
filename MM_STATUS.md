# Multimodal RCA status · 16 December 2026

## 16 December 2026 · MM11 complete

**MM10 NO-GO stands.** The frozen half-trace outage hit every observed route target and spared every travel target. On training-only forward queries, randomizing the lost services changed FULL vs equally augmented concatenation from +2.50 to −7.12 percentage points. The 256 draws repeat the same incidents. No further tuning or validation/test access. This is an exploratory diagnostic.

[MM11 report](docs/research/MM11_DECISION.md) · [Protocol](docs/research/MM11_PROTOCOL.md) · [Draw-level results](docs/research/MM11_HITS.json) · [Summary](docs/research/MM11_SUMMARY.json) · [CI 49752934352](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49752934352)

The local CPU audit reproduced 60/60 historical model hashes and all 585 baseline ranks. Job 153268535254 passed 23 tests and checked the public ledger without telemetry. Run `python -m scripts.audits.mm11_verify` for offline inspection. No pending jobs. The test stays sealed and validation remains spent. No main merge.

## Prior MM10 decision


**MM09A-R and MM09B executed. MM10 NO-GO for test advancement.** Independent chronological validation achieved 18/20 top-1 for 2_C_FULL vs 14/20 for boosted metrics and 19/20 for both plain concatenation controls. Strongest clean fusion wins. No positive block lower bound. Missing 66 counts against all methods. Error 73 ranks the correct service second. Validation spent. No tuning, no more jobs, no access to 81–100, RCAEval test or RE3. Preserve earlier negative evidence below.

[Scientific decision](docs/research/MM10_DECISION.md) · [Complete paired evidence](docs/research/MM10_VALIDATION.json) · [Replay](docs/research/MM09_10_REPLAY.md) · [Verified Actions artifact](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49723469246/artifacts/16964888855)

Pre-access code 1d9d629dbc541e868b156788b046ad267938c1a9. Inventory 49710825021. Upstream 49717138969. Frozen replay 49719282866. Independent receipt verification 49723469246, 17 tests passed, all 15 model hashes and both decision tables match. Only offline verification is needed for this completed package. Archive expires 2027-03-16. No main merge.

---

# MM status — 2026-12-15
- Scope: mandatory multimodal RCA; Q1/APC=0. MM-00 complete.
- MM-01 remains FAIL / repair verification pending. First run 49313000297 artifact 16772533140; second run [49338360828](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49338360828) artifact 16782328461 (13062 bytes, SHA256 f4aef6410de9567b0573a031f982a25f0929897f591e91515defc28a854d86e5; downloaded, hash and CRC verified).
- Second run at ac7311880932dc0ec5d6bc68a3f55b3ecd9af7fb: 2/6 passed (SS metrics/logs); 4/6 failed (OB/TT trace timestamp epoch incompatible with index anchor). Metrics/logs successfully read for all six. No training; zero heldout telemetry downloaded per artifact.
- Repair commit 639b4a401cc4545408f64b62622de8370d802e8a: explicitly convert datetime resolution to seconds, compare trace clock to observed metric clock rather than assuming index anchor units, record Arrow dtype and numeric range and require unique scaling. This is a diagnostic repair, not validated alignment. Push-triggered workflow configured; new run not yet visible at last check.
- Next: inspect Actions for repair commit, verify artifact, then check exact time overlap, anchor units and service mapping before MM-02. If clock still fails, inspect recorded diagnostics and source schema, do not guess offset. MM-02–05 pending. No main changes or paid resources.

## Third run — 2026-12-15
- Run 49363545235 failed, artifact 16794299908, 13303 bytes, SHA256 a97105aa191a50bbf0d7da4220e763752c84f6ce1b2920c731b70ce564155ecf verified with ZIP CRC. 2/6 PASS, 4/4 trace clocks incompatible; zero heldout telemetry downloaded per summary.
- Trace time Arrow large_string, parsed min=max per batch around epoch 1797231420–1797280500 (Dec 2026), whereas metrics are Jan 2024. Suspect implicit date insertion on time-only strings, not proven without raw clock samples. Do not infer an offset or claim alignment.
- Commit bc847f99ef25020d107869bad1ec0f9d9b097b8b rejects implicit date parsing and adds bounded clock samples, schema and explicit span-start alternatives diagnostics. Next: inspect push-triggered run; establish source timestamp semantics before any alignment or MM-02. No new model metrics.

## Fourth run — 2026-12-15
- Run 49388099128 failed; artifact 16805229988, 13568 bytes, SHA256 fa1cab1e4d69a6adc87b6d1a184b4c186d401d96162545fdae39086c7eee00ce independently verified with ZIP CRC. 2/6 PASS; zero heldout telemetry downloaded per summary.
- Confirmed raw trace time is HH:MM in all four sampled cases. Explicit startTime integer clock uniquely scales by 1e6 into observed metrics interval in all four batches. startTimeMillis exists in schema but values not yet verified. No arbitrary offset.
- Repair 3aba3c13195421f914aa6b9f4405f28b02775850 selects startTime microseconds, requires startTimeMillis agreement within 1.01 ms and all sampled spans inside metric interval. Strict check may expose legitimate boundary differences; inspect rather than silently relax. This is unvalidated code, not PASS. Next inspect push-triggered run, then service mapping and full-window coverage before MM-02. No training or SOTA scores.

## Fifth run — 2026-12-15
- [Run 49411607630](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49411607630) SUCCESS at 3aba3c13195421f914aa6b9f4405f28b02775850. Artifact 16819005660, 14016 bytes, SHA256 52918ff4bd7ad3ae268360ab462e2693866362a565ad788ba1443f80151ac213 independently matched; all seven ZIP members CRC OK, embedded commit matches.
- Bounded schema smoke PASS 6/6 (OB 2, SS 2, TT 2); metrics/logs 6/6, trace clock 4/4, max observed startTime vs startTimeMillis delta 0.999213 ms (rounded up). Source revision 8b6c06a7a15bcecdbf70b611a13b789c5925dc17. Independent manifest check: 360 rows, 117 group hashes, zero groups crossing splits; train/validation/test 216/72/72. No heldout telemetry downloaded per summary. RE3-SS has zero test and RE3-TT zero validation under current manifest; do not claim per-suite coverage.
- MM-01 schema smoke PASS, overall alignment/feature gate remains pending: first 4096 log/span rows are not full-window features; verify actual diagnostic-window coverage, service mapping and candidate coverage on same six development cases. No RCA score or training. Next implement bounded full-window alignment/service feature audit, then MM-02. No new experiment launched in this closure step; no main changes.

## Full-window audit implementation — 2026-12-15
- Commit 31d1b8d2999f86f5e0c6688dd7f12b43083bfa7d extends existing push-triggered smoke workflow with streaming full-table audit on same six training cases, 120s pre/post injection windows, explicit span clocks, per-column/per-service coverage counts and exact/prefix mapping candidates. No inferred offsets or label-driven mapping. Mapping is explicitly REVIEW, not validated. 5M rows/file and existing 120MB/file caps. No fitting or holdout telemetry.
- Actions snapshot: [{"id":49411607630,"status":"completed","sha":"3aba3c13195421f914aa6b9f4405f28b02775850"},{"id":49388099128,"status":"completed","sha":"bc847f99ef25020d107869bad1ec0f9d9b097b8b"},{"id":49363545235,"status":"completed","sha":"639b4a401cc4545408f64b62622de8370d802e8a"}]. No duplicate dispatch. New artifact pending; no new measured results yet. Next inspect run/artifact, validate mapping against source naming and candidate coverage; do not advance MM-02 until reviewed.

## MM-01B — mapping and feature extraction — 2026-12-15
- Full-window run [49449023260](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49449023260) SUCCESS at 31d1b8d2999f86f5e0c6688dd7f12b43083bfa7d. Artifact 16837696255, 28848 bytes, SHA256 424bd9925b4c577e4b3cae7c535375cef03a4badf46b7bc96be4d55d68c1b3a0 independently downloaded, ZIP CRC OK. Six full windows audited, mapping_validated=false, no training/held-out telemetry.
- Source-supported mapping: upstream TORAI fse26 RCAEval/e2e/torai.py blob 03e2bfb006a1c6351c8e88ab2653c1a4996ba08e lines 184–185, 224–226 splits metric prefix and maps frontendservice -> frontend. MM-01B exact reviewed metric suffix; preserve distinct DB/exporter/external names, no fuzzy prefixes, union observed modality identities; absence masks separate from zero counts. Offline reanalysis of audit names gives 12/12 OB, 15/15 SS, 68/68 TT candidates (two cases each); all metric columns have recognized suffix. Metric-only services 1,1,5,4,16,16; three-way observed coverage 6,6,0,0,21,20. Counts are from existing audit, not a new feature run.
- New source f9fd132a7700af086dae86e96c2bf8f16b321784, five regression tests b292368bab7ff174bd5fd5ca5d2f55dbe41b6080, workflow b633f4d34a1ecd7fa7c01bfde73f08db414727bb. Run [49452517349](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49452517349) queued at last check. It verifies original ZIP and all exact source bytes, executes tests before data acquisition, extracts per-service metric median shifts, log count/text hashed distributions, span count/duration/within-window graph edge shifts on same six training cases, then checks root inclusion only after features. No raw text export, no training or heldout data. Retrospective injection-aligned diagnostic windows; span durations not a causal online prefix claim; log text leakage audit remains necessary before fitting.
- Next: inspect 49452517349 logs/artifact; if successful verify SHA256, root coverage, feature null masks and counts, then MM-02 official TORAI/multi-source BARO baseline on matched development cases. Do not rerun old MM-01, or start another parallel job while MM-01B active. If failure inspect exact exception before any repair; regression tests before next push. No SOTA score yet. No main changes.

## MM-01B closure and MM-02A launch — 2026-12-15
- MM-01B COMPLETE for six-case development feature smoke: [run 49452517349](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49452517349) SUCCESS, commit b633f4d34a1ecd7fa7c01bfde73f08db414727bb, artifact 16838991181 (21253 bytes; SHA256 214dff27dcb36da5a971c058fe5f9651e13726e6405d5e7b0c4dcbfd8775219d; independently verified ZIP CRC and digest). Five tests pass, six root labels in candidate sets, 190 service-incident vectors, 1034 mapped metric columns, six null log distribution shifts, no training or heldout telemetry. Wall 10.17s, max RSS 428860 KiB. Counts are not localization accuracy.
- MM-02A code e284fa706666d3aeddfb18a8e95220f40dba66b8, tests f8388ecfbb5e24900e9b6f5e03be3ec1feb3a03a, workflow d983c4ea597b11b1ed3089f350f1572fc78bbf11. Run 49453060875, status in_progress, conclusion null. Fixed metrics-only, log-count-only, trace-only, M+L equal, M+L+T equal and exploratory text-inclusive fusion on existing six training cases; labels read from verified index after scoring. Pessimistic ties, zero/absent evidence abstention, full denominators, three-source subset separately. No fitting or heldout telemetry, no SOTA claim. TORAI official metadata query only, pinned official source eeadab4f797ed7a0012958fb86f0e4af621ddba6; public Figshare API unavailable through web inspection, retry metadata in runner. Official TORAI requires Python3.8 patched causal-learn and processed RE2 input; not yet run. Next inspect actual MM-02A artifact and metadata, then implement exact matched development-case official baseline adapter; do not mistake six-case simple diagnostic for SOTA validation. No duplicate jobs, no main changes.

## MM-02A closure / MM-02B official baseline pilot — 2026-12-15
- MM-02A COMPLETE: run 49453060875 SUCCESS, d983c4ea597b11b1ed3089f350f1572fc78bbf11, artifact 16839106751 (3239 bytes, SHA256 f7870b859909101ecf5f42ff71db43f35cd4b7d3d8632cc7a045a2d2437cbf82, verified digest/CRC and commit). 3/3 tests. Six preobserved training cases, AC@1 M 5/6, L 1/6, T 0/6 (two absent), ML 2/6, MLT 2/6, MLT-text 2/6; MRR .889/.285/.142/.528/.510/.533. On four 3-source cases M 3/4 and fusion 1/4. Diagnostic negative transfer of equal fusion, not proof of novelty or generality; no training or holdout telemetry. Figshare metadata SUCCESS: 31925976 v1 file 63402423 torai-data.zip 91262227 bytes MD5 c92a42bedf7cac33764d0e7fb42544c5, license fields null; no redistribution.
- MM-02B official pilot code 0b9c15b25321b0a6c956eab1f23f659438771155, tests dec19cf63863ab8597ce2b68eed08ae17cc02356, workflow 041e7608080e97787bc7014810259439039717f4. Run 49462756950 in_progress . Pinned upstream RCAEval eeadab4f797ed7a0012958fb86f0e4af621ddba6, Python3.8 official TORAI lock and official causal-learn patches; direct TORAI/mmbaro functions. Strict HTTP Range-only reader of official processed archive, 20MB read cap, select six previously fixed training cases via exact scenario+injection anchor; never fetch whole archive or extract heldout members. Central directory and selected member CRC/SHA256, no full archive MD5 verification. 120s each side, not paper's 300s; processed inputs and candidate sets differ from MM02A; pilot only, not a fair final SOTA comparison. Missing or failed cases retained in denominator. No raw telemetry export. Next inspect exact run/logs/artifact before dispatch; if range unsupported do not fall back to whole archive without explicit change to data boundary; if environment fails diagnose and use official pins; if succeeds verify matched inputs and per-case results, expand bounded development cohort and feature-leakage audit before fitting. No main changes, no claimed SOTA win.

## MM-02B closure / MM-02C matched development expansion — 2026-12-15
- MM-02B COMPLETE: run 49462756950 SUCCESS at 041e7608080e97787bc7014810259439039717f4, artifact 16842798326 (10769 bytes, SHA256 2e9ecfe06c5a7ca18eff17e34acf9310eac05b5b11dc51b5c4e1b2b39e992ace independently verified ZIP CRC). 5/5 tests; TORAI and MS_BARO each 6/6 AC@1/AC@3, MRR 1.0, 12/12 successful calls. Exact scenario and anchor matched; selective range transfer 2168161 bytes /155 requests, whole archive MD5 not verified. Official OB candidate sets include 1–2 extra names relative to MM01B. Elapsed 1m47.08s, peak RSS 201612 KiB. No training/heldout telemetry, 120s pre/post rather than paper 300s, processed-vs-raw differences; six-case ceiling, not fair final SOTA comparison.
- MM-02C frozen protocol 565b11dbe6cb1befee8bba886310acd9ad0ee00a; script a2879874158a3b6d66687c3cef707c3dd4bff9af, tests d337c49f84a14150dd8b545bc4c16ad126826382, workflow 7eed2f9f43e66d9330f576387af2c89f503237a3. Run 49464282576 in_progress . 30 new RE2 train incidents, 10 each OB/SS/TT, one per group, excluding six old groups. Frozen lowest group hash, lowest hashed case ID within group. Same processed data input for TORAI/MS_BARO/M/L/T/MLT equal; numerical per-service features and separate labels, no fit. Verify source index, anchor match, range cap and member hashes, failures retained. No raw log text or graph encoder yet; preprocessing provenance and leakage checks still needed. Next inspect exact run and artifact; if completed verify all 30 cases, coverage, out-of-union ranks, timing, then train lightweight ranker with grouped train-only internal folds, fixed ablations; preserve original validation/test. No duplicate workflow or main changes. No SOTA win/novelty claims.

## MM-02C closure / MM-03A first actual training — 2026-12-15
- MM-02C COMPLETE: [run 49464282576](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49464282576) SUCCESS, commit 7eed2f9f43e66d9330f576387af2c89f503237a3; artifact 16845140028, 103940 bytes, SHA256 20d4897e4b29b2c6f4833751ed2978571beafcdd9af45d4309945bede68e73e6 verified ZIP CRC. Three tests, 30 distinct groups/30 root coverage, 969 service rows, all 180 calls executed, official ranks no outside-union candidates. AC@1 TORAI 27/30, MS_BARO 24/30, M 15/30, L 3/30, T 6/30, MLT equal 12/30. MRR .927037/.868704/.675040/.251731/.312500/.591566; T has 14 absent or zero-root scores, L two, included in denominator. Selective transfer 10304614 bytes/763 requests; elapsed 6m48.29s, max RSS 256056 KiB. No heldout telemetry.
- MM-03A protocol frozen at 89f4b149aaef8eefd2c901e25722a2bc37921e29; actual CPU run in ChatGPT attached container, no new Actions job. Script e3c3fdc0fddda71844e28ea592962bd92707d750, local git blob deff053681622a77e025f02c85b04eb5607f4840, SHA256 f81a44cb84eebb6d2dc65f5550d635fc077b7ee3960485479002cf8c9900f4cc. sklearn 1.8.0, numpy 2.3.5, fixed five group-disjoint internal folds (24 train/6 dev, stratified systems), 20 fits, 480 distinct case-model-regime evaluations, 1.133s wall. Private result mm03a-evidence.json SHA256 cea0f313604f012c8acd0fa98bf200237af8b008d5034bb4c79460e7838b0609 delivered to user, no case-level data uploaded to repository. Clean AC@1 M/CONCAT/QUALITY/CONFLICT 22/22/22/20 of 30; all AC@3 29/30; MRR .834444/.847222/.847222/.807937. Against TORAI, CONCAT 2 gains/7 losses, CONFLICT 2 gains/9 losses. Clean CONCAT system top1 OB9/10 SS9/10 TT4/10, CONFLICT 8/9/3. AC@1 in no-logs 22/22/21/22; no-traces 22/20/20/20; permuted-logs 22/23/22/22. CONFLICT vs QUALITY clean 0 gains/2 losses; no-logs 1/0; no-traces 0/0; permuted 1/1. Synthetic feature-level interventions only, no perturbed TORAI/BARO, no fair robustness advantage. All records still development; no original validation/test. No new model superiority or confirmed novelty. Technical COMPLETE, incremental conflict hypothesis not supported by first pilot.
- Important design limitation: QUALITY adds case-constant coverage/gap terms to a linear scorer, which do not directly change within-case ranking (may influence fitted coefficients). It is not a genuine adaptive weighting baseline. Next MM-03B: implement a genuinely context-dependent modality gate with explicit score×quality/discordance interactions or small pairwise ranking model, matched non-adaptive controls, fixed development round budget. Prioritize Train Ticket errors and evaluate actual official baselines on the same telemetry corruption protocol before any robustness claim. Review closest ARMOR/MUSE/TVDiag/EASE-RCA methods, upstream preprocessing leakage, and add further grouped training cases only from frozen split. Preserve original validation/test and all negatives; no repeated tuning on test, no main changes. DOT should check for active jobs and resume from this checkpoint; no duplicate MM-02C/MM-03A. Do not claim global SOTA or Q1 ready.

## MM-03B — adaptive gating and hard-case analysis — 2026-12-15
- Actual CPU training complete; see docs/research/MM_03B_ADAPTIVE_GATE_RESULTS_20261215.md. Verified same MM02C archive, 45 fits/1080 evaluations, three seeds, 5 group-disjoint folds, 3.183s. Code e4ba3c2322ae99050334c5e84e6be2d2d4e3a027 verified blob de08d43fbb64d47b966f478e7fda68c74cefaac2. Gradient and mask checks PASS. Static/quality/conflict clean top1 20/19/20 of30, below TORAI27 and MM03A CONCAT22. No-logs 16/17/17, no-traces 17/17/18, permuted logs 19/20/20. Three seeds same ranks. Actual same-fold gate weight variation .2016 max for conflict; no clean gain over static. TT conflict 4/10. LP oracle 29/30 strict top1 feasible, all 10 TT; 9/10 gate errors feasible; label-aware diagnostic not deployable. Private JSON SHA256 b0f0636df34f44d405ab8e81296bad5b53780be5705461ff06718c210a60c499. Generic adaptive/missing-aware fusion overlaps ARMOR, MUSE, TVDiag; scientific HOLD.
- MM03B matched official stress workflow aab3c5c8ad897e119bf2cb3887838c27d1d428a0; run 49480788853 in_progress. Compare TORAI/MS_BARO on same 3 telemetry interventions, verify feature equality and source hashes, no holdout; 180 calls planned. Do not claim matched robustness before verified results. Next inspect exact run and artifact; avoid duplicate jobs. Two exploratory rounds on same 30 groups now exhausted: do not keep tuning them; expand frozen train groups or stronger temporal/raw modality evidence, with leakage checks and strong comparators, before independent validation. No main merge, no paid compute, no new manuscript or SOTA claim.

## MM-03B final closure / continuous Codex handoff — 2026-12-15
- Matched stress [49480788853](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49480788853) SUCCESS, executed aab3c5c8ad897e119bf2cb3887838c27d1d428a0; artifact 16850743661, 35848 bytes, SHA256 4f7b7988e0bcb87b0a49ab71f241180d76f9966b8ada228ce7fe4c0204dfcc8f verified against actual ZIP, all 10 members CRC OK, embedded commit correct. 3 tests passed, 90 unique case-regime rows/90 feature matches, 180/180 official calls executed, no failures/absent ranks or outside-union candidates. TORAI AC@1 clean/no_logs/no_traces/permuted_logs 27/26/25/27 of30; MS_BARO 24/24/23/24; learned conflict 20/17/18/20. Stress TORAI MRR .91333/.88069/.93000 and MS_BARO .86876/.84524/.86876. Runtime 7m30.31s, peak RSS 257420 KiB, 10304614 bytes/763 range reads, zero heldout telemetry. Same development interventions, not production robustness or independent confirmation. MM-03B technical COMPLETE, scientific hypothesis NOT VALIDATED; no SOTA superiority.
- User requests continuous Codex execution rather than fragmented chat prompts. Handoff file [MM_CODEX_CONTINUOUS_HANDOFF_20261215.md](docs/research/MM_CODEX_CONTINUOUS_HANDOFF_20261215.md), commit 88c8204220a15a046b90075dd65ccc3c0f4b7f7b. Next MM-03C enlarged frozen training cohort and feature provenance, MM-03D stronger temporal/propagation multimodal ranker, MM-04 matched robustness/novelty, MM-05 independent evaluation only if warranted. Do not repeat two exploratory rounds on old 30. Codex intended primary experiment owner; status HANDOFF READY, no Codex execution confirmed yet. DOT should read checkpoint and monitor only while handoff is active; no competing writes/duplicate jobs. Existing task configuration not changed here. No new experiments launched in closure, no original validation/test access, no main merge, no paid resources. Keep multimodal mandatory and preserve Q1/APC=0 objective.


## MM-03C · cohort verified, Codex executing
Verified MM01 run 49449023260 archive 16837696255 by digest and CRC. Direct enumeration 147 RE2 train cases in 49 groups. See [protocol](docs/research/MM_03C_PROTOCOL.md). No active run at handoff HEAD a9ac1fa, latest five branch runs complete. No new model score. DOT monitor only.


## MM-03C · extraction submitted
Local four feature and intervention tests passed. Seven shards x21 cases, five processed regimes, two official functions. No raw inputs exported. Inspect Actions, no score assumed.


## MM-03C · raw increment
Processed job 49526367745 active, seven shards past upstream install. Separate raw log/trace workflow with six local tests across two suites. No raw content exported. No scores yet.


## MM-03C · selective TT recovery
Raw run 49526612966 failed on strict JSON nonfinite at first TT row in six jobs. All seven ZIPs CRC and digest verified, retain 102 OB/SS rows. Shard 3 success. Recovery restricts to 45 TT rows, records nulls and counts, forces double log duration. Processed 49526367745 still active. Six local tests passed.


## MM-03C · raw provenance
Recovery 49526910472 retained all 45 TT records. Job 152480746793 failed one raw log two-sided window check, no replacement. All 13 raw archives verified by CRC and digest. Exclude raw status features across systems, TT has no observed status codes, 2052 edges with undefined change. Numeric latency and counts remain usable. Processed run 49526367745 underway.


## MM-03C · clock audit
Probe 49527356951 completed. One TT log has 146141 rows but 0/0 inside the window, so mask it without offsets. ARMOR v2 MD5 matched, D1/D2 pickle pipeline only. Processed 49526367745 shard 3 failed invalid metric time in one OB case. Reread only this incident under the same 20 MB cap, no timestamp imputation, preserve failures.


## MM-03C · fit-only clock sensitivity
Run 49527746543 found 258 nonfinite timestamps, 3 blank, no reversal in OB pilot repeat. Strict primary retains the failure. Check if independently timed rows alone provide the entire unique 240-point grid for sensitivity only. Tests accepted 240 points and rejected 239. Same 20 MB range limit, this one incident only, no imputation.


## MM-03C · complete with recorded failures, MM-03D active
Runs 49526367745, 49526612966, 49526910472, 49527746543 retained partial failures, 49527356951 and 49528021913 successful. See MM_03C_RESULTS.md and digest registry. Strict support 146/147 incl all 57 development cases. Both official methods evaluated, four TORAI assertions. No live extraction.


## MM-03D · first round done
180 fits, 2964 seed-ensemble rankings, no seed disagreement. LOCAL clean 47/57 equals TORAI, BOOST 53/57. Strict processed path and separate RAW/DIRECTED. See MM_03D_ROUND1.md. No live jobs.


## MM-03D · completed, MM-04 analysis
Round 2 complete, 135 fits. Both rounds exhausted. REV 54/57 clean, B_ML 53/57, TORAI 47/57, MS_BARO 45/57. Proceed with fixed evidence and prior-art comparison only. No live jobs or validation/test access.


## MM-04 · bounded validation warranted, scientific HOLD
REV clean +12.28 pp and stressed +7.46 pp over TORAI on 19 groups, +0.88 pp stressed against B_ML in a single incident. Source review complete with documented unsupported comparators. MM-05 restricted validation check only after freeze. No test access. No live jobs.


## MM-05 · frozen before validation
Training-only 21 model digests reproduced byte-for-byte. No holdout telemetry accessed yet. See MM_05_PROTOCOL.md. Selection budget zero.


## MM-05 · validation submitted
Pre-access freeze 252fec5191ca21a90ac633d40d65589c857baa84. 11 validation-only shards, no test reader. No tuning or alternative selection.


## MM-05 · validation closed · test sealed
**HOLD, stop under the frozen rule.** MM-03C, MM-03D (both rounds), MM-04 and MM-05 validation executed. [Decision](docs/research/MM_05_DECISION.md). Validation 53/66 clean and 215/264 stressed for REV, TORAI 47/66 and 192/264, MS_BARO 49/66 and 198/264, boosted metrics only 54/66 and 216/264. Only the positive stress delta versus metrics condition failed. Validation spent, original test and RE3 telemetry untouched. No further search, model switch, test run, manuscript or main merge. No active research jobs.


## MM-06 · independent read-only reproduction COMPLETE
See [MM_06_REPRODUCTION_20261215.md](docs/research/MM_06_REPRODUCTION_20261215.md), report commit 71687d089f10f863d0ce91e87db854dd2813e1c7. 34/34 registered ZIPs verified SHA256/CRC, 21/21 rebuilt frozen model hashes identical, exact 330-row x9 validation ledger digest reproduced. All ten frozen conditions recounted, nine pass; B_M positive stress delta fails (-0.3788 pp). HOLD unchanged. Private archive 4046748 bytes SHA256 52b4822acea6762c327a5a876aa938297db8ce83b8fecad157ecdcf392903e04 delivered to user; no private telemetry or predictions committed. No new experiments, holdout access, model selection, main merge, or active jobs. Current protocol complete; do not restart training/tune on spent validation. Next scientific research requires a distinct prospective protocol and fresh evidence, preserving multimodal scope; no new protocol authorized/launched here. DOT monitor only.


## MM-07 · conditional utility feasibility COMPLETE (separate branch)
- Protocol a2d7fcfab14e41c2e83899255d70da26bbd22980; results [MM_07_RESULTS_20261215.md](docs/research/MM_07_RESULTS_20261215.md) commit 5f68244fa78c931527ed17ac5896183e592539a3. Actual 50 CPU fits, 912 ranks, 57 development cases/19 groups, no validation/test read. Paired router clean 51/57 vs M52/F48; stressed 86/171 vs M50/F89/confidence80. Positive stress delta vs always fusion failed; 4/5 conditions. Synthetic feature-level conditional utility supported, router scientific NOT VALIDATED. No tune on same 57. Old MM05 HOLD and branch retained. AnoMod public metadata CC BY4, code MIT, file access/schema not verified; MicroServo secondary unverified. Next bounded fresh-source feasibility only, no automatic holdout run or further router fitting. Private script/evidence delivered user, SHA256 and replay command in result report. No new Actions triggered, no DOT config changes, no main merge. No confirmed novelty or Q1 readiness.


## MM-08 — telemetry and independent benchmark feasibility launched (2026-12-15)
- Separate branch research/mm-08-telemetry from MM07 cd38fcaf8a09a7d281ca953aa7e879c9202d19aa. Prior MM05 HOLD and MM07 negative router decision unchanged. Protocol [MM_08_PROTOCOL_20261215.md](docs/research/MM_08_PROTOCOL_20261215.md) frozen at 346cf2bf6e9282b3bb547c1f80c41128243219ff before any scoring. No original validation/test/RE3 access or new router tuning.
- New source leads: TaskProto Zenodo 18859856 v1 published 2026-03-04 CC BY 4.0, SN_Dataset.zip 64 MB MD5 a0fb50d1e55d8984e95ec4df3590729a, TT_Dataset.zip 36.6 MB MD5 7cf5ed18879c80394f80cee7053fcbfa. Official README and record explicitly derived from Eadro 7615394, so one lineage; exact original terms and actual archive/independence still need verification. TaskProto source HEAD 598fc3c56c2c891c4f81b1aabb5f25fcfe6d3dc1: SN label blob dc9646861562c28fdbd45f3f168f58f551e9127d and TT label blob 7fbaa4cf0d383b24895b2ea4b407a1142f63f8af split windows within the same injection; metric blobs 70280a320fc2878d302d3ba1e5060d204f739969 and a6fc4943d1bae102b1a3273e80fe0b89809c7ab5 choose candidate services from labels. Do not inherit those splits or label-derived roster. AnoMod public landing/API still unavailable via web; MicroServo access/license unverified. Mendes Zenodo 22942816 September 2026 has independent-looking collection and injection logs, 7.8GB total; metadata-only alternate, rights and lineage not confirmed.
- Actual workflow commit 92d9ba98953572defe593ab5e10573afbff0b6ed, [run 49564012430](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49564012430). Benchmark job 152611143143 queued, telemetry job 152611143760 in_progress at preflight. Telemetry script b241c868b4233c1a6a6a3548806e0ffa2ea338d4, score script eb80fc669e5a05cdc86ba4d26fdebe9d52783105, metadata/ZIP audit 1484e76ffe969f6787974df50a5f6cbb59da0a3f, five regression contracts 3505f78b3b4fd316214485c9561cb3a4e7a09a58. Verify original shard0 clean features/source hashes; 21 train incidents (6 OB,6 SS,9 TT), seven groups, four regimes, 84 planned incident-condition pairs/168 official calls. Three fixed same-learner fits using other 126 attempted train cases; no parameter search. Simulated service25/burst30/cadence5 on processed telemetry frames before feature extraction, no raw capture or production claim. Benchmark bounded metadata + checksum/CRC/fault-label inventory only if original/derived open permissive terms and metadata verified; no external model evaluation. No new measured accuracy, tests pending at last check. Inspect both jobs/artifacts and record actual counts, exact hashes and failures before any scientific decision. If metadata blocked, report rather than download unverified sources. No duplicate launch, no main merge, no DOT config changes.

- MM08-A metadata job 152611143143 SUCCESS, artifact 16891488007, 2821 bytes SHA256 8b3f7cc823ec3a8241a4dab1c21b1d83e77229e9125dcfbf62082cb40ea8f6df independently verified CRC and embedded 92d9ba9 commit. Zenodo API returned exact records: AnoMod open CC BY4, AnoMod.zip 201917396 bytes MD5 30c5835190c3550c5efc34d6be4f9238; TaskProto open CC BY4 two files 100606984 bytes, original Eadro open but blank license, so HOLD and no archive fetched. Mendes open CC BY4, file inventory ~7.8GB; metadata-only fallback. MicroServo returned 15726 bytes, license unverified. No raw archive fetched in A1, no model scores. Switch priority to AnoMod based on confirmed metadata (not outcomes). Amendment 49027a9a27759d0ad5f73fb3ffdae603a08bd728 permits exactly one bounded AnoMod archive verification; code f555e6cd0531b2dd800d5fb9374cc58afb5132b3, workflow 07029f94ca37664cffea80fd189789f522eddb43. Separate [run 49564675898](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49564675898), job 152613521680 in_progress archive/inventory audit. Original telemetry job 152611143760 in_progress official extraction, upstream lock/test install step and retained train-artifact retrieval succeeded. No MM08 accuracy yet. Next inspect both complete artifacts, verify SHA256/CRC and measured counts, report unsupported cases and actual oracle feasibility. No duplicate run or new fitting beyond fixed three controls, no original test access or main merge. DOT monitor only; configuration unchanged.


## MM-08 telemetry COMPLETE / AnoMod diagnostic recovery — 2026-12-15
- [Results](docs/research/MM_08_RESULTS_20261215.md) commit 058e33fd8e4622170af4da61594134683320b1f5. 3/3 artifact digests and CRC verified. 49564012430 success, 49564675898 failure. 21/21 clean feature matches, 84 feature records, 5 tests, 125/126 train records from 42 groups, 3 fits, 420 ranks. REV clean20/21 vs M19/F19/TORAI19/BARO16; stress48/63 vs M46/F47/TORAI12/BARO40. TORAI 42 IndexError under temporal grid shifts, crediting failures as hits REV delta -9.52pp. Both REV stress gains vs M are same TT order-delay repeat2 in two regimes, root metric absent REV0/12 vs TORAI3/12. Scientific HOLD; no SOTA or validated novelty. No old validation/test/RE3 access. Do not rerun telemetry or tune on these cases.
- AnoMod acquisition exact bytes201917396 MD5 and SHA256 verified by runner (5086808ff4f2039b88c106cd996f4b9a7148675e20f66ee1718c511b95eb120a); inventory blocked by unlabelled assertion, not transfer failure. One bounded targeted directory diagnostic code e6d513ce767414238dab29b8a6e6bb794c71be6e workflow d7626993833646d92ac62fdc8d59ba99cbcfe0d0, [run 49568467925](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49568467925) in_progress. Original caps and uniqueness checks unchanged, exact range first max8MB, one full byte-exact fallback only if needed. Output exact gate counts; no decompression on failed cap. Next inspect diagnostic artifact and if eligible design selective member/episode oracle audit before external model scores. No duplicated job, no main merge or DOT change.


## MM-08A2R COMPLETE / MM-08A3 selective feasibility — 2026-12-15
- A2R run 49568467925 SUCCESS, artifact 16894941950 (2327 bytes, SHA256 1b48ed8d1f0cf5eb4c15e1364d95e2f12fd2961221307ee7df7049bdd218ee79, independently verified CRC and embedded d7626993833646d92ac62fdc8d59ba99cbcfe0d0 commit). Exact archive bytes verified by runner; directory 44291 unique entries, zero unsafe, declared 3076340723 bytes exceeds 3GB cap by 76340723. No full archive member CRC or oracle checked; benchmark HOLD. Coverage files dominate; M/L/T directory file counts 1158, not episodes. Preserve old failure and cap.
- [Selective protocol](docs/research/MM_08_A3_SELECTIVE_PROTOCOL_20261215.md) commit b033cb33dc7124dc4ebbf5037578fd910d0524bc; code dc5a3190de7a6a9d9c872f26a2c0915a216455fa; workflow 5461455a61c69209bc6b5cb79ccc4480e4bf067f, [run 49571041125](https://github.com/buponbon/Microservices-RCA/actions/runs/49571041125) in_progress. One pinned retrieval, selective read only M/L/T and bounded metadata, no coverage/API extraction, 1GB aggregate cap, 128MB per member, strict CRC streaming, schema and possible run matching only. If scope too large use deterministic bounded subset. No scored labels, external model fits or original test access. Technical success does not certify root oracle; inspect actual artifacts and stop if no credible explicit label/clock linkage. No new downloads beyond this attempt without evidence. No main merge, DOT unchanged.


## MM08-A3 COMPLETE / alternate ground-truth feasibility
- [A3 results and A4 scope](docs/research/MM_08_A3_RESULTS_20261215.md) commit ad6927f803e11607598eb1da04d2372f82d80a7b. A3 run 49571041125 SUCCESS; artifact 16895667981 SHA256 d628d2ad489f960d8245cc41ee896288b599bf9d72e51d62df41b70c7ae08672 independently verified CRC and embedded commit. 45 selected files (39 metadata, 6 schema samples), 121703412 bytes, zero read errors; full selected scope 2400621330 bytes exceeds cap. TT 13 exact triplets, SN 13 candidate triplets recovered offline from all 39 retained metadata records using actual YYYY-MM-DD_HH-MM-SS collection suffix, no collisions. Collection_Timestamp only, no verified injection target/interval. AnoMod benchmark HOLD; no further identical downloads. No score.
- A4 bounded alternate source Mendes 22942816 official README reports explicit 180 TT injection records and natural metric-name mismatch (5/8 feature types zero), not independently measured. Read only three small source files (116123 bytes cap), verify checksums, CRC and explicit label interval/schedule schema; no large telemetry archive or scores. Code 869e5b9bffb46009cd8a508a7dca3901de81f262 workflow b0d549aa6f3d1ed1b63ef04f03e1e1582471a5d4, [run 49581876279](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49581876279) in_progress. Next inspect artifact, only progress to prospective selected telemetry alignment if labels and resource feasibility support it. Old MM05/MM07/MM08-B HOLD unchanged. No test access, training, main merge or DOT changes.


## MM08-A4 label structure PASS / A5 selective archive feasibility — 2026-12-16
- [A4 results and A5 scope](docs/research/MM_08_A4_RESULTS_20261216.md) commit ed6d4578ca71847904a4797f0058809333b90a80. Same A4 run 49581876279 initially timed out, rerun job 152958209281 success. Both artifacts 16899927653 and 16935148307 independently verified SHA256/CRC/commit. 180/180 records, 30 groups six repeats, explicit service and fault and Unix intervals; schedule multiset matches; zero identity/UTC/duration/recovery-order/adjacent fault overlaps; 720 naive UTC fields checked against Unix. Label structure PASS, not verified causal oracle or independent telemetry alignment. No scores or telemetry reads. Old benchmark HOLDs unchanged.
- A5 bounded central-directory feasibility, script 5ae01dc23725bab3de3605260001cfc2a45a3e69 workflow 014a6d0161732e9d7619f8964693651c83541e1d, [run 49692656558](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49692656558) in_progress. Two pinned TT archives, 8MB exact HTTP Range cap each, no full fallback or member reads; README and checksum reverified. Report actual directory access and monolithic-member blocker before prospective telemetry alignment. No test/RE3, training, new SOTA scores, main merge or DOT changes.


## MM08-A5 COMPLETE / A6 campaign-specific linkage — 2026-12-16
- [A5 results and A6 protocol](docs/research/MM_08_A5_RESULTS_20261216.md), commit 73eca47e3fa367f47d14155280a12ff75c23c920. A5 run 49692656558 SUCCESS, artifact 16952050813 4073 bytes SHA256 58bbe29cc6352580e07fb902fbbfac4f2337c5de10b097fa5a97b46d354bab68 independently verified CRC and commit. 3 tests PASS; 2 exact range directories, 1361717 bytes, six requests. Prepared archive monolithic 8 files, failure archive 9791 files, 2422 per M/L/T/events by directory counts, 103 additional log-category files. No actual payload hash/CRC verification yet. Publisher distinguishes anomaly and failure campaigns (failure = 100% packet loss); do not assign A4 anomaly labels to failure telemetry. No full download.
- A6 script c7cf2106deb4518cce28255c81034b839b7b5253 workflow 913006deebbabdc717e933b738fb32b631d0da27, [run 49694189289](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49694189289) in_progress. Freeze one failure ZIP metadata audit and first/middle/last complete snapshot schema probes, exact range cap20MB/550 requests, no full fallback; compare A4 anomaly intervals for diagnosis only. No feature scores or fit, no raw telemetry export. Inspect artifact for failure-specific explicit label/interval evidence, source README schema, complete folders and actual payload CRC before prospective MM09. All prior HOLDs preserved; no original test/RE3, no main merge, DOT unchanged.


## MM08-A6 COMPLETE / A7 oracle and temporal alignment submitted — 2026-12-16
- [A6 closure / A7 freeze](docs/research/MM_08_A6_RESULTS_20261216.md) commit 1f36e0d61fabf66ab82fe6c4e2a2cfdbf7d74d83. A6 run 49694189289 SUCCESS, artifact 16951946805 17815 bytes SHA256 d5134023c531d11db4327e4357bfbd5230959f5350df1e25408faf2f7d40bfed independently verified ZIP CRC and embedded commit. Four contracts PASS. 2422 complete snapshot folders, zero A4 anomaly-interval overlap, 99/100 explicit failure candidate intervals, five services, 345 timestamp folders in candidate intervals, 12/12 sampled members CRC verified; one metadata HTTPError, 3310068 bytes/347 requests. No benchmark qualification.
- A7 script 7fe01e1f781c51d8bef158a4f11e96f95601ca8f, push workflow 679292cdc8153da8b0988f2fdd3068937d7d380e. Recheck complete failure-label structure, schedule/clock/exclusion consistency and five fixed episodes (max 30 M/L/T members), report real time coverage, duplicate/finite counts and exact/prefix service-name evidence; cap unchanged, no score/fitting. Workflow run not visible in initial query; inspect before any duplicate launch. No original validation/test/RE3 access or main merge, DOT unchanged. A7 scientific result pending; MM09 contingent on actual alignment evidence, no performance claims.


## MM08-A7 COMPLETE / MM09A actual-clock benchmark gate launched — 2026-12-16
- A7 run 49697480650 SUCCESS, artifact 16954141382 SHA256 82d7f103b7576abb23046ce3abf9746bab4626356fe0212cdb478f13f4fc6960 independently verified all four ZIP members and embedded commit. 8 contracts, 103/103 metadata, 100 labels, zero reported oracle issues, 27/27 sampled payloads CRC, 83114 trace clock pairs zero disagreements. Actual metrics span folder-127 through folder-68 seconds, all 27 nominal windows empty, one trace stale by another minute, one episode without nominal active folder. A7 oracle PASS / alignment HOLD. No benchmark qualification.
- [MM09–10 protocol](docs/research/MM_09_10_PROTOCOL_20261216.md) 2171aeaf03bd6b2ee399df2adb2f3dd36250e2b5, code 230850fe1d2cc25cecc4b1b7711b3285893ca538, workflow 9f019bdac51f24882a82cbc0113eb2ed86b32c2c. Freeze metadata hash digest, planned chronological split 60/20/20, 5 fixed training pilot episodes; verify actual timestamps, no correction of raw clocks, exact metric suffix roster, constant-zero vs missing evidence, retain unsupported. 20MB exact range cap. MM09B and MM10 conditional, not implemented or run yet; no new score, no validation/test telemetry, no main merge, DOT unchanged. Inspect run before further dispatch.


## MM09A technical COMPLETE / scientific HOLD — continuous Codex handoff
- Run 49699057902 job 153091575123 SUCCESS; artifact 16953448559 9304 bytes SHA256 90e8e15e3f28276b1eefaaec6f38411cc01f278f368e026dee6e630b0b6532d0 independently verified digest, 5 ZIP member CRCs, embedded commit 9f019bdac51f24882a82cbc0113eb2ed86b32c2c. Nine contracts PASS. Manifest digest be25ba3a1008736f441edf2fe23c0e96d160a8d166c856c0419b5d64ec20a006; 100 planned pairs, zero shared snapshot, 60/20/20. Actual pilot 1/5, 22/30 modality clocks pass, root union 10/10; index 1 active and 3 pre all three modalities 60s older than hypothesis; index 2 pre and 8 pre traces alone older. No model fits, no Mendes validation/test telemetry, 6163926 bytes/402 requests. HOLD unchanged; no benchmark qualification.
- [Continuous Codex handoff](docs/research/MM_09_10_CODEX_CONTINUOUS_HANDOFF_20261216.md) commit 84f7d42bea8b57d1c002ae53788a8bfdf6716609. Codex primary experiment owner proposed; first bounded actual-clock recovery MM09A-R, then MM09B training and MM10 scientific validation only after evidence gates. Existing MM05 HOLD and sealed RCAEval holdouts preserved. No new job launched, no main merge, no paid resources, DOT configuration unchanged. HANDOFF READY, Codex execution not confirmed. ChatGPT independent research/evidence review.

## 2026-12-16 • MM09A-R prospective freeze

Original 1/5 HOLD retained. Both predecessor ZIPs verified. See docs/research/MM_09AR_FREEZE.md. Next run pinned metadata preparation then 12 bounded training shards. No scores or new telemetry yet.

## 2026-12-16 • MM09A-R execution

Freeze 30cc94a. Five local contracts pass. Run python3 -m scripts.audits.mm09r -1 then supply pin/r-1.json and run python3 -m scripts.audits.mm09r N for N=0..11 via mm09r.yml. Verify run artifacts before any fitting.

## 2026-12-16 • MM09A-R technical recovery

Run 49705538272 pin artifact 16956004321 passed, 4 requests and 1424079 bytes. Train shard 1 job 153113389595 timed out at the ZIP directory, zero payloads. Preserve initial artifact 16957256654. Resume this shard once with prior 3 requests, 62 charged and 22 received bytes included. Other shards continue unchanged.

## 2026-12-16 • MM09B conditional freeze during acquisition

No fit or telemetry score. See docs/research/MM09B_FREEZE.md. Official EASE source now verified at ss2lyf/EASE-RCA de07ed3a1bea226937088b8041aa6c7af5730c94, superseding earlier unavailability. Runs 49705538272 and 49705935984 pending. Generate receipts before running python -m scripts.audits.mm09_verify .

## 2026-12-16 • MM09 implementation and MM10 overlap

14 local tests passed via python -m unittest discover -s tests -p 'test_mm*.py' on the staged MM08, MM09R and model tests. Source and design in MM10_OVERLAP.md. Freeze 281fde7. Still acquiring, no model fits or scores. Run python -m scripts.audits.mm09_model . results 1 and 2 only if the independent verifier passes. No changes to holdouts.

## 2026-12-16 • MM09A-R recovery of six checkpoints

Five complete train shards and six cancelled after four episodes each in 49705538272. All eleven training artifacts CRC and SHA verified. 48/49 aligned so far, including debugging pilots. Shard 1 recovery still separate. Resume only 25,30,40,45,50,60. Reserve both possible HTTP attempts for every in-flight record, plus all expanded sizes, before any retry. Share a single renewed central directory inside metadata allowance. Keep index 22 failure and every missing member. No model scores.

## 2026-12-16 • Transport recovery startup correction

49708671820 read directory once, 2 requests, 1360602 bytes, artifact 16957149808, SHA256 9aa540e1bdcc67d9f1596aa779060f5ebfefcf3524752bb26c1b61f01769e7f1. Local initialization error before any telemetry retry. Corrected, verified budget accounting offline for all six workers, reuse same directory. No additional payload allowance.

## 2026-12-16 • MM09A-R PASS under new freeze only

Run 49708864719 recovered all six remaining snapshots. 58/60 eligible, 53/55 fresh across all five services. No cross-injection reuse among observed members. Excluded 22 missing aligned active and 10 after job timeout (job 153114453211 cancelled, valid CRC artifact with final result at 1203.18s). MM09_GATE.json includes 59 physically aligned pairs for inventory diagnostics including late 10. Debit and request totals include conservative unseen reservations. Original pilot remains 1/5 HOLD. Local model and official EASE development running. Launch TORAI and MS-BARO with mm09-official.yml. No validation/test reads.

## 2026-12-16 • MM09B round 1

300 fits and 117 official EASE calls complete. See MM09_ROUND1.md. Second and last round in progress, matched RCAEval run 49710025218 in progress. No validation/test.

## 2026-12-16 • MM09B screen positive, MM10 prospective freeze

588 chronological fits, 45 final fits. Matched official run 49710025218 artifact 16958488763 SHA256 f871ed758e68c9f1222b9d3399815321ad7fb95de98845b8e8ac827e0e3cd78d, 234/234 calls returned. MM09_SCORES.json includes all controls. MM10_VALIDATION_FREEZE.md controls subsequent validation only. No validation/test telemetry at this commit. Refit via python -m scripts.audits.mm10_lock . results under locked versions and single thread.

## 2026-12-16 • MM10 execution

Blind validation acquisition uses exact code and parameters at 1d9d629dbc541e868b156788b046ad267938c1a9, via mm10-validation.yml. No tuning or test access. Collect val-0 to val-9, verify and score once.

## 2026-12-16 • Validation startup

49710773610 YAML failure before any job or payload. Use a multiline install step. Same locked commit and resource caps.

## 2026-12-16 • MM09B replay and MM10 validation inventory

Validation run 49710825021 uses 1d9d629 without training changes. 17 local contracts passed. Final 15 model ensembles rebuilt identically in a separate directory, 48/53 train roots lost a previously visible trace and only two were the unique disappearance. See MM09B_RESULTS.md. No validation scores yet.

## 2026-12-16 • MM10 in progress

Run 49710825021 has seven verified inventory ZIPs (1,2,3,5,6,7,9). Await 0,4,8. No accuracy read yet. Keep 66 missing in denominator. Do not rerun acquisition. Save names and SHA256 digests as MM10_RECEIPTS.json, then verify all partitions via mm10_score.load before scoring. Offline replay guide staged.

## 2026-12-16 • MM10 all ten inventory artifacts available

49710825021 all jobs complete. Seven CRCs verified separately before scratch executor disconnection. Recheck all ten against service SHA256, member CRCs and split guards on Actions. Use locked upstream code. No test access, no tuning. Store validation outputs in Actions.

## 2026-12-16 • MM10 upstream validation complete

49717138969 job 153151530581 verified inventory and ran both pinned RCAEval methods. Artifact 16962472502. Reconstruct local execution via mm10-replay.yml after executor disconnect. Require exact model SHA256 and blind order equality, no rescoring for selection.

## 2026-12-16 • MM10 NO-GO — test sealed

Run 49719282866 job 153158612099, artifact 16963831121. Exact 15/15 model hash recovery, 19 blind orders verified. 18/20 hits vs 14/20 boosted M and 19/20 for both clean-trained concat controls. Frozen screen fails. Validation spent, no model changes, no test. See MM10_VALIDATION.json. Reconstruct lost development ledgers from the locked code for offline audit only, without repeating validation.

## 2026-12-16 • MM11 diagnostic lock

Existing MM10 NO-GO remains binding. See MM11_PROTOCOL.md for a bounded post-decision audit on previously scored training folds. No new model selection, no validation/test reads.

## 2026-12-16 • MM11 train-only diagnostics measured

60/60 recovered model hashes, 585 historical ranks checked. 23 tests passed. In the 40-query forward cohort, FULL vs 2_C_CONCAT goes from 70% vs 67.5% on the fixed half-trace mask to 66.28% vs 73.40% on average over 256 redraws. Active-only deletion reduced FULL despite no active target trace to delete. MM11_SUMMARY, MM11_LEDGER, MM11_HITS and MM11_INPUTS saved. Pending independent ledger checks. No validation or test inputs.

## 2026-12-16 • MM11 independent ledger check

python -m scripts.audits.mm11_verify passed locally. One offline CI verification, no data acquisition, no model fitting. FULL vs augmented concatenation across random half-trace draws produced 24 wins, 24 ties and 208 losses. Draws reuse the same queries.
