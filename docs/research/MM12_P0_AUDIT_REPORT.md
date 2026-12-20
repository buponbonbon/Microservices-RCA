# MM12-P0 feasibility audit

**RCA100 v1.1 is eligible only for a controlled missingness pilot.** No P1, model training or natural outage claim. MM10 NO-GO stands. AnoMod remains on hold.

## Recovery and provenance

The original local audit commit `3a9a958` was unavailable after the cloud environment changed. This report and [manifest](../../artifacts/audits/MM12_P0_MANIFEST.json) reconstruct the recorded run output, including all 18 case rows used in the aggregate calculations. Individual file receipts, the full original script and original test files were unavailable. Run `python -m scripts.audits.mm12_p0_audit` and `python -m pytest tests/test_mm12_p0_audit.py -q` to verify the recovered figures offline. The replacement verifier does not replay raw data.

The original audit started from 39967fc. [MM08-A3](MM_08_A3_RESULTS_20261215.md) examined 39 metadata files and six schema samples (121,703,412 bytes). TT and SN each had 13 complete triplets. Collection_Timestamp did not establish the injection interval or target. No new AnoMod cases were opened. HOLD_EVIDENCE, collector label UNKNOWN.

The original RCA100 run used [AgenticOpsEval](https://www.aiops.cn/gitlab/aiops-live-benchmark/agenticopseval/-/tree/69cf36430b43024d02530c610b1a4738b5c9a7fb/RCA100), Alibaba Cloud AIOps Team and [Cai et al.](https://doi.org/10.48550/arXiv.2606.29193). Respect [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), including attribution, marking changes, noncommercial use and ShareAlike for adaptations. No telemetry or answer key is distributed here. Tree checksums refer to Git tree bodies. The 106-file key matched the pinned Git tree and 103 case identities. Ten disagreements between root_cause_entities and typed outcome targets plus one deployment stayed unspecified. The resulting counts were 77 service, 15 node, zero verified pod or multi-level and 11 unspecified.

Python Random(42) shuffled 20 sorted expected_fault_id strata among service cases. One ID was drawn from each of the first 18 sorted member lists in shuffled stratum order. The original freeze preceded telemetry acquisition. Only task identity, version and alert_window were taken from task.json. The 126 case files (639,596,508 bytes) included 90 readable Parquet files. Original counts were 1,559,169 metric rows, 9,736,267 logs, 8,779,286 spans, 262 alerts and 4,521 events before filtering.

## Findings

Use half-open alert windows with 60-second bins including the final partial bin. The active fault interval and independent arrival times were unverified. Across 126 bins, 25 contained target spans and 59 contained any candidate service span. These are coverage observations, not active-fault loss rates.

| Target coverage | Cases | Usable caller | Also sibling |
|---|---:|---:|---:|
| None | 5 | 2 | 1 |
| Partial | 13 | 11 | 4 |
| Full | 0 | 0 | 0 |

Metric Unix microseconds, ISO log times with offset and span Unix nanoseconds gave median positive within-stream gaps of 30 s, 0.280 ms and 0.965 ms respectively (18, 17 and 18 cases). Log and span gaps describe events. 5,194 zero metric values were distinct from 243 missing/nonfinite values. Root names appeared in metric entity_name in 18 cases, log content in 16 and alerts in four. These overlaps indicate possible leakage.

The caller view discarded target records and used only other services' client spans. It required a unique HTTP/RPC destination from direct host or cluster attributes matched to the static service roster, a timestamp, explicit HTTP/gRPC result or OTel 1/2 and nonnegative duration matching end minus start. No server join or rpc.service-only inference. Of 785,619 surviving clients, 462,918 mapped uniquely, 457,390 also had outcomes and 22,619 qualified calls reached the target. Five cases lacked a verified edge and eight more lacked a second destination from the same caller. NOT_EVALUABLE counts remain null. Oracle deletion tests signal readability only. It neither simulates full collector loss nor distinguishes collector-drop from outage. Collector label UNKNOWN.

Before deletion, the M/L/T presence mask grouped 19 candidates per case. No root was unique. Group sizes ranged from 2 to 15 with median 12. Majority rate was 9/18. Mean reciprocal group size 12.1587% divided by mean reciprocal candidate count 5.2632% gave 2.3101. This triggers DIAGNOSTIC_FLAG under the original descriptive rule (unique fraction ≥50% or ratio ≥2). The oracle reference is not fitted accuracy or a standalone stopping rule.

Only four cases had both initial target coverage and an evaluable sibling. The controlled scope is narrow. No validation or test expansion is authorized by these results.
