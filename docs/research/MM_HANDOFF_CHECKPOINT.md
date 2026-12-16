# Multimodal RCA · research/mm-08-telemetry · 16 December 2026

## 16 December 2026 · MM11 complete

**MM10 NO-GO stands.** The frozen half-trace outage hit every observed route target and spared every travel target. On training-only forward queries, randomizing the lost services changed FULL vs equally augmented concatenation from +2.50 to −7.12 percentage points. The 256 draws repeat the same incidents. No further tuning or validation/test access. This is an exploratory diagnostic.

[MM11 report](MM11_DECISION.md) · [Protocol](MM11_PROTOCOL.md) · [Draw-level results](MM11_HITS.json) · [Summary](MM11_SUMMARY.json) · [CI 49752934352](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49752934352)

The local CPU audit reproduced 60/60 historical model hashes and all 585 baseline ranks. Job 153268535254 passed 23 tests and checked the public ledger without telemetry. Run `python -m scripts.audits.mm11_verify` for offline inspection. No pending jobs. The test stays sealed and validation remains spent. No main merge.

## Prior MM10 decision


**MM09A-R and MM09B executed. MM10 NO-GO for test advancement.** Independent chronological validation achieved 18/20 top-1 for 2_C_FULL vs 14/20 for boosted metrics and 19/20 for both plain concatenation controls. Strongest clean fusion wins. No positive block lower bound. Missing 66 counts against all methods. Error 73 ranks the correct service second. Validation spent. No tuning, no more jobs, no access to 81–100, RCAEval test or RE3. Preserve earlier negative evidence below.

[Scientific decision](MM10_DECISION.md) · [Complete paired evidence](MM10_VALIDATION.json) · [Replay](MM09_10_REPLAY.md) · [Verified Actions artifact](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49723469246/artifacts/16964888855)

Pre-access code 1d9d629dbc541e868b156788b046ad267938c1a9. Inventory 49710825021. Upstream 49717138969. Frozen replay 49719282866. Independent receipt verification 49723469246, 17 tests passed, all 15 model hashes and both decision tables match. Only offline verification is needed for this completed package. Archive expires 2027-03-16. No main merge.

---

# Multimodal RCA checkpoint · research/mm-restart · 2026-12-15

MM-05 · validation closed · test sealed

**HOLD, stop under the frozen rule.** MM-03C, MM-03D (both rounds), MM-04 and MM-05 validation executed. [Decision](MM_05_DECISION.md). Validation 53/66 clean and 215/264 stressed for REV, TORAI 47/66 and 192/264, MS_BARO 49/66 and 198/264, boosted metrics only 54/66 and 216/264. Only the positive stress delta versus metrics condition failed. Validation spent, original test and RE3 telemetry untouched. No further search, model switch, test run, manuscript or main merge. No active research jobs.

Freeze 252fec5191ca21a90ac633d40d65589c857baa84 before da26289d3febd51c67dcd77816ce2454f39f2fcf. Run 49529884680 complete with shard 7 failure (152491122348), 11 verified ZIPs, 65/66 supported, unsupported case counted. Earlier train jobs 49526367745, 49526612966, 49526910472 partial, 49527356951 probe success, 49527746543 strict failure and 49528021913 sensitivity success. All jobs stopped. MM_03C_RECEIPTS.json and MM_05_RECEIPTS.json contain exact IDs and digests. 14 tests passed. Both rounds exhausted. Next permitted action under this protocol is read-only reproduction. No unfinished training, tuning or test access.

See [replay](MM_REPLAY_20261215.md) for environment and full commands. From private archive directories, check `python -m scripts.audits.mm_05_recount evidence fitted`. For fresh replay from retained artifacts use

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m scripts.audits.mm_03c_verify evidence --fetch
python -m scripts.audits.mm_03d evidence fitted
python -m scripts.audits.mm_03d_revision evidence fitted
python -m scripts.audits.mm_04 evidence fitted
python -m scripts.audits.mm_04_attribution evidence fitted
python -m scripts.audits.mm_05_freeze evidence locked
cmp locked/freeze.json docs/research/MM_05_FREEZE.json
python -m scripts.audits.mm_05_score evidence locked fitted --fetch
python -m scripts.audits.mm_05_recount evidence fitted
```

No search or retrigger. Do not interpret bootstrap intervals as confirmatory. Any future model work would need a new scientifically justified protocol. Preserve this HOLD and negative history.

Prior verified run 49480788853, artifact 16850743661. Preserve all historical negatives. Validation used once. No test access. Do not duplicate live jobs. See MM_CODEX_CONTINUOUS_HANDOFF_20261215.md.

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
