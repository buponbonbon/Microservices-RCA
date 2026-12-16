# MM10 • Independent chronological validation and scientific decision

**16 December 2026 · NO-GO for advancing this mechanism to the test set.** The development-selected interaction ranker beats metrics alone on the point estimate. Both clean-trained concatenation controls recover every eligible validation target. The proposed ranker misses one. No Q1, novelty, SOTA, robustness superiority or cross-system generalization claim follows. The original MM09A pilot stays HOLD at 1/5. The amended eligibility screen passed independently of scoring.

## What was executed

The [pre-access lock](https://github.com/buponbonbon/Microservices-RCA/commit/1d9d629dbc541e868b156788b046ad267938c1a9) records data, code, fitted parameters, comparators and decision criteria. Development used 53 fresh training pairs with four expanding time folds, two algorithms, two fixed rounds and three seeds. Conditional logistic ranking and histogram boosting compared M, L, T, ML, MT, concatenated, directional, mask, pre-only, quality and interaction designs. The selected conditional model learns on equally weighted original, no-log and half-trace versions of each training injection. Features use service aggregates and trace-linked parent edges without service ID predictors. No pretrained backbone is implicated. The 588 development fits and 45 final fits count configurations and seeds, not independent observations. [Development](MM09B_RESULTS.md) and [overlap review](MM10_OVERLAP.md).

The fixed selection requires 60-second measured UTC windows inside fault and outside blocked pre-periods. No folder clock correction. 58/60 training cases qualified, of which 53/55 were non-pilot. Training episode 10 was late and 22 lacked a complete active minute. Five pilot episodes were used for inventory diagnostics only. Individual missing streams and constant-zero signals are distinct. Validation 61–80 yielded 19 aligned pairs spanning all five target services. Case 66 had three failed member reads and no eligible pair. Every method receives zero for it. Nine validation incidents had at least one inventory error, including 66. A selected complete pair proves alignment among successfully read members, not completeness of the remote archive. No cross-split payload, folder, selected window or phase-feature reuse was detected among the observed records. All 19 runner order hashes matched the offline candidate order. No case replacement or further adjustment.

## Prespecified results

Primary AC@1 is hits out of 20. Secondary AC@3 and MRR also count all 20. Stress columns give top-one counts. Every method returned ranks in all 57 eligible case/regime calls. [Complete paired results and ranks](MM10_VALIDATION.json).

| Method | Top 1 | AC@3 | MRR | Logs absent | Half trace services absent |
|---|---:|---:|---:|---:|---:|
| 2_C_FULL | 18/20 | 0.95 | 0.9250 | 16/20 | 15/20 |
| 1_C_M | 12/20 | 0.80 | 0.6996 | 12/20 | 12/20 |
| 1_H_M | 14/20 | 0.85 | 0.7892 | 14/20 | 14/20 |
| 1_C_CONCAT | 19/20 | 0.95 | 0.9500 | 15/20 | 6/20 |
| 2_C_CONCAT | 17/20 | 0.95 | 0.9000 | 16/20 | 15/20 |
| 1_H_CONCAT | 19/20 | 0.95 | 0.9500 | 16/20 | 15/20 |
| 1_H_REV | 17/20 | 0.95 | 0.8833 | 16/20 | 12/20 |
| 2_C_ADD | 16/20 | 0.95 | 0.8750 | 16/20 | 15/20 |
| 2_C_GRAPH | 17/20 | 0.95 | 0.9000 | 16/20 | 16/20 |
| 2_C_T | 14/20 | 0.90 | 0.7946 | 14/20 | 4/20 |
| 1_C_MASK | 13/20 | 0.80 | 0.7394 | 1/20 | 3/20 |
| 1_C_PRE | 4/20 | 0.30 | 0.2859 | 4/20 | 0/20 |
| 2_C_QUALITY | 16/20 | 0.95 | 0.8750 | 16/20 | 14/20 |
| 2_C_MT | 16/20 | 0.95 | 0.8750 | 16/20 | 13/20 |
| 2_C_ML | 14/20 | 0.85 | 0.7892 | 11/20 | 14/20 |
| TORAI | 0/20 | 0.00 | 0.0572 | 0/20 | 0/20 |
| MS_BARO | 1/20 | 0.10 | 0.1455 | 1/20 | 1/20 |
| EASE | 0/20 | 0.00 | 0.0660 | 0/20 | 0/20 |

FULL has 18/19 top-one and 19/19 top-three conditional on eligibility. The only error, episode 73, is route-service at rank 2 behind train-service. The same confusion occurred twice in development. Both unaugmented concatenation controls, boosted metrics and trace-only got 73 right. This diagnosis is descriptive. No change was made after validation. C and H denote conditional logistic and histogram boosting respectively. Prefix 2 denotes exposure to the controlled erasures in training.

| FULL against | Wins/losses | Δ AC@1 | 95% paired injection interval | 95% paired block interval | Exact two-sided p |
|---|---:|---:|---:|---:|---:|
| Stronger M (1_H_M) |5/1|+.20|[0,.40]|[−.10,.50]|.21875|
| Each clean-trained concat |0/1|−.05|[−.15,0]|[−.15,0]|1|
| Matched removal of cross terms (2_C_ADD) |2/0|+.10|[0,.25]|[0,.20]|.50|
| Graph without quality/cross terms (2_C_GRAPH) |1/0|+.05|[0,.15]|[0,.15]|1|

Intervals use 10000 paired resamples, seed 20261216, four contiguous five-episode blocks for the dependence sensitivity. Four blocks are too few for precise inference. P values are unadjusted and do not account for repeated target dependence. There is no statistical evidence of a reliable advantage over the strong controls. On the two stresses FULL ties 1_H_CONCAT at 16 and 15 hits. Under half-trace removal they exchange three wins each. Comparisons against weaker stress baselines alone would overstate benefit.

### Evidence and limits

* Missingness is informative in this particular failure campaign. Across 53 fresh eligible training and 19 validation pairs, all 72 roots lack active trace observations. In validation 18 had pre traces, 12 had active logs and none had complete root telemetry. There is no complete-root comparison stratum. Mask-only achieves 13/20. Fluctuating coverage, service workload and the injected 100% packet loss are confounded. This does not validate robustness to natural collector outages under other faults.
* Validation repeats the same targets in the same system. Auth accounts for 8/19 eligible cases. This temporal holdout is separate from model fitting, not independent evidence about new services, faults or systems. The protocol uses known incident boundaries, not live fault detection.
* Official TORAI, Multi-source BARO and EASE-RCA calls used pinned implementations and identical five-second summaries, with documented cadence adapters and native null handling. Their unexpectedly weak transfer to these short windows cannot establish native benchmark superiority. No proxy numbers are assigned to unsupported recent learned systems. See [prior-art matrix](MM10_OVERLAP.md). The publisher's complete paper/dissertation comparison remains unresolved.
* The hypothesized contribution is directed loss of incoming traffic relative to still-active sibling destinations, modulated by other views. The matched interaction ablation improves by two hits but its lower bound is zero. Ordinary concatenation performs better. The defensible result is a benchmark-specific distinction between multimodal utility and incremental algorithmic value. No empirical basis remains for presenting this interaction as necessary or novel in the literature.

## Cost on the validation runners

Per eligible episode, batch one, single-threaded numerical libraries. Times are p50 / p95. Throughput is serial work divided by measured component time, not sustained load capacity.

| Scope | Latency | Episodes/s |
|---|---:|---:|
| Ensemble inference and sorting | 0.128 / 0.211 ms | 7462 |
| Five-second summaries through ranking | 36.54 / 53.55 ms | 25.81 |
| Raw selected members to summaries | 195.27 / 289.23 ms | 4.79 |
| Paired sum of aggregation and ranking pipeline | 233.16 / 342.26 ms | 4.04 |
| Offline retrieval, alignment, aggregation and ranking, paired stage sum | 383.58 / 545.71 s | 0.00286 |

Peak validation worker RSS 274024 KiB (267.6 MiB) includes dependencies, ZIP buffers and inventory work. Validation used 491 range attempts, 118916875 received bytes and 139175782 charged. The sums combine separately timed stages within each episode. They exclude the time to observe a fault, collect a minute and schedule a job. No live end-to-end latency or production SLA is established. See the JSON for exact distributions and upstream call times. Raw transfer varied greatly and is not an inference cost.

## Decision and preservation

Coverage, positive point increment over ADD and average stress non-regression passed. Clean superiority over the fixed controls and positive block lower bounds failed. Validation is spent. **Stop. Do not access 81–100, RCAEval test or RE3.** No parameters, labels or gates changed in response. No running jobs remain for this package.

* [Inventory](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49710825021), all ten completed. Workflow parse failure 49710773610 read no data.
* [Upstream validation](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49717138969), artifact 16962472502, SHA256 0734484da7dd9628a5e080ce18b91ecd2604b065e77d66e1d88f5feb4081c518.
* [Locked replay](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49719282866), artifact 16963831121, SHA256 08910b915be49ff66ba207981518501c8c7542888cea283a6b83e12f01e0f03e. Scratch disconnected after seven local validation ZIP checks. Actions verified all ten and reproduced 15/15 ensemble hashes including fitted scales before comparing labels. There was no fallback to newly selected models.
* [Final audit](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49723469246), job 153172334929, [evidence ZIP](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49723469246/artifacts/16964888855), artifact 16964888855, 3470080 bytes, SHA256 1cc2f9b649fda3250410dcef42b36a63e84b2104865cd851f95a114f785ea6e7. Retention through 16 March 2027 per Actions. 17 tests passed. Rebuilt the development ledgers after scratch loss, compared both decision tables, verified six partial ledgers and 15 frozen models. Repeated development timings differ. Validation was read from its saved ledgers, with no second fitting decision. The artifact contains derived features and models. It excludes raw archive contents. [Offline instructions](MM09_10_REPLAY.md).
