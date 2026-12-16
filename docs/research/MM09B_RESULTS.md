# MM09B development results • 16 December 2026

## Selection and performance

See MM09_GATE.json, MM09_DIAGNOSTICS.json, MM09_SCORES.json and MM09_RUNTIME.json. Two locked rounds completed. The 588 fits are repeated folds, seeds and ablations, not 588 independent experiments. Query folds start after injections 20, 30, 40 and 50. The first fold trained on only 14 eligible episodes. Index 22 had no complete active minute and scores zero for every method. All 39 other queries return ranks in each regime. Worst tied rank for our scores, author order for external outputs. AC@1 is hits per 40 planned episodes. No synthetic result replaces observed performance.

| Method | Hits | AC@3 | MRR | No logs hits | Half trace hits |
|---|---:|---:|---:|---:|---:|
| 2_C_FULL | 37 | 0.975 | 0.9500 | 35 | 28 |
| 1_C_FULL | 37 | 0.975 | 0.9500 | 36 | 22 |
| 2_C_ADD | 34 | 0.975 | 0.9083 | 34 | 28 |
| 2_C_GRAPH | 36 | 0.975 | 0.9375 | 34 | 27 |
| 2_C_QUALITY | 36 | 0.975 | 0.9292 | 32 | 25 |
| 2_C_MT | 33 | 0.975 | 0.8917 | 33 | 27 |
| 2_C_ML | 23 | 0.925 | 0.7473 | 23 | 23 |
| 1_C_M | 23 | 0.875 | 0.7175 | 23 | 23 |
| 1_H_M | 21 | 0.725 | 0.6675 | 21 | 21 |
| 2_C_T | 36 | 0.9 | 0.9040 | 36 | 10 |
| 1_C_L | 20 | 0.725 | 0.6335 | 0 | 20 |
| 1_C_CONCAT | 36 | 0.975 | 0.9375 | 34 | 17 |
| 2_C_CONCAT | 36 | 0.975 | 0.9292 | 32 | 27 |
| 1_H_CONCAT | 33 | 0.95 | 0.8882 | 28 | 21 |
| 1_H_REV | 30 | 0.95 | 0.8464 | 29 | 25 |
| 1_C_MASK | 27 | 0.75 | 0.7383 | 2 | 9 |
| 1_C_PRE | 8 | 0.35 | 0.3440 | 6 | 5 |
| 1_Z_equal | 0 | 0.025 | 0.0474 | 0 | 0 |
| EASE | 0 | 0.025 | 0.0828 | 0 | 0 |
| TORAI | 0 | 0 | 0.0522 | 0 | 0 |
| MS_BARO | 0 | 0.1 | 0.0946 | 1 | 0 |

C is conditional logistic ranking. H is histogram boosting. Prefix 2 uses fixed matched erasures in training. The selected 2_C_FULL ties round 1 in AC@1 and MRR and wins on mean stress AC@1. It loses one log-out case vs round 1 and gains six under trace erasure. Its trace-only control includes directional graph features. The no-fit Z scores use standardized absolute changes and equal fusion. All folds and protocols are exploratory. Selection and the small number of blocks invalidate treating these intervals as confirmatory.

| 2_C_FULL vs | Wins/losses | Δ AC@1 | Paired 95% interval | Four-block 95% interval |
|---|---:|---:|---:|---:|
| 1_C_M |15/1|.350|[.175,.525]|[.300,.400]|
| 1_C_CONCAT |2/1|.025|[−.050,.125]|[0,.075]|
| 2_C_GRAPH |1/0|.025|[0,.075]|[0,.075]|
| 2_C_ADD |3/0|.075|[0,.175]|[0,.150]|

The excess interaction is promising against ADD but not securely isolated from the simpler model. Both clean mistakes were adjacent route-service failures (24 and 25) ranked second behind train-service. Pre-only identifies 8/40, masks alone 27/40. The sole campaign has 100% packet loss. Across 53 non-pilot pairs, no active target span appears, 48 targets had earlier traces and only two were the sole disappearing service. Fourteen to 26 services have no active span per case. Therefore missingness carries signal but is ambiguous. No fully observed root stratum exists. This cannot establish robustness to unrelated collector failures. Flags or HTTP 4xx/5xx are an observable error proxy, not adjudicated fault labels. Socket, workload, error and both latency metrics are constant zero at every eligible target, distinct from a missing channel.

## Comparator and runtime limits

All 351 official development calls succeeded on the aligned aggregate inputs, all output 41 ranks. The three zero top-1 counts are a serious transfer warning. Windows are shorter than the papers, use aggregate five-second bins and do not include the gap between pre and fault phases. Original RCD rescales/strides internally. EASE uses a trailing three-bin median, emits warnings on empty normal log series and uses its own handling of null deviations. Forward filling spans does not encode service disappearance as a separate feature. Missing service-log columns remain null. Neither rank ties nor missing raw baselines were repaired after seeing results. No assertion of superiority under native benchmark protocols. The confirmed implementation availability supersedes the MM04 literature entry, not its measured results.

Three seeded models agreed on the candidate root ranks. The last-fold ensemble was replayed on 10 forward cases 20 times each, one CPU thread per process. Rank-only median 0.100 ms and p95 0.295 ms. Full feature construction from summaries and ranking took 42.36 and 54.13 ms, 23.1 episodes/s. Peak process RSS 195212 KiB including dependencies. Runner extraction and transport are separate. Do not compare raw timings across machines as speedups.

The exact 45 final fits (15 configurations times three seeds) were reproduced byte-for-byte in a second directory before validation scoring, including learned scaling and model bytes. No hyperparameters changed. Historical RCAEval decisions remain binding. Independent validation on a later portion of the same campaign is necessary and cannot establish cross-system transfer.
