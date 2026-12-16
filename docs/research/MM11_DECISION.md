# MM11 • Does the choice of missing services change the conclusion?

**16 December 2026 · Post-decision diagnostic.** The answer is yes on these development queries. The fixed outage favored the proposed ranker over concatenation trained with identical augmentation. Randomizing which services lost traces reversed that comparison on average. MM10's decision stands. There is no justification for another tuning round, a test read or a superiority claim.

## Scope and provenance

The [protocol](MM11_PROTOCOL.md) was committed at ec85ce76817780f8c78fa73effafc00373e6ca46 before these additional measurements. Earlier outcomes were known. This is an exploratory audit on used training folds, with no new validation or test reads. The four historical chronological splits used 14, 23, 33 and 43 earlier eligible training incidents respectively. They queried 21–30, 31–40, 41–50 and 51–60. Each AC@1 denominator is 40, including unsupported injection 22 as zero. Pilot incidents never enter fitting or scoring. No new model or hyperparameter was selected.

The local CPU replay reproduced all 60 original model hashes (5 configurations × 4 folds × 3 seeds) and 585 original ranks (39 eligible × 5 × 3 regimes). Each new perturbation used those same models. The 349,440 perturbed decisions represent repeated measurements on just 39 injections (7 transformations × 256 draws × 39 × 5). Each batch's first draw was cross-checked with an independent transformation of the service dictionaries, including the parent-child graph. The full audit took 78.53 s with peak process RSS 451100 KiB on the local executor, excluding the separate support audit. These figures are audit costs, not online latency.

## Half-trace deletion

A draw removes half the services in the union with available trace records, rounded down, including incident edges. All models see the same draws. Both-phase removal uses the same service set before and during the fault. Phase-specific removal selects from that same union, so the number actually affected in either minute may differ. The historical fixed rule sorts a hash of service names. The randomized alternative samples uniformly without replacement independently for each query and draw. Both use the same cardinality. No missing metric or log values are introduced by this experiment.

| AC@1, percent | FULL | ADD | Plain C concat | Augmented C concat | Plain H concat |
|---|---:|---:|---:|---:|---:|
| Unmodified | 92.50 | 85.00 | 90.00 | 90.00 | 82.50 |
| Original fixed set, both minutes | 70.00 | 70.00 | 42.50 | 67.50 | 52.50 |
| Random set, both minutes | 66.28 | 71.32 | 50.35 | 73.40 | 60.53 |
| Random set, pre only | 70.08 | 78.32 | 82.83 | 88.51 | 82.50 |
| Random set, active only | 66.00 | 66.63 | 57.72 | 72.00 | 60.53 |

FULL and ADD use conditional logistic ranking with matched erasure augmentation. ADD omits the final excess-traffic interaction terms. C is conditional logistic ranking, H is histogram boosting. The controlled comparison against augmented C concat is particularly informative because training data, loss and augmentation match.

* FULL minus augmented C concat changes from +2.50 percentage points to −7.12. Over 256 redraws FULL wins 24, ties 24 and loses 208. Randomized both-phase mean difference has a four-block bootstrap interval of [−13.05, −1.19] points. For pre only it is −18.43 [−23.78, −13.22], and for active only −6.01 [−15.10, +3.09]. FULL still beats both unaugmented concat models on average in the both-phase regime. Conclusions depend on the control.
* FULL spans 55.00–76.56% between the 2.5th and 97.5th percentiles across both-phase redraws. Its Monte Carlo standard error for the mean is 0.36 points. This spread is variation in the simulated outages, separate from sampling uncertainty over incidents.
* No service at the true root had an active trace. Deleting only active trace records therefore removes no observed root spans. FULL falls by 26.50 points, losing 10.60 clean hits per draw on average and gaining none. This shows sensitivity to other candidates' evidence. Peer-dependent features and changes in the competing ranks both remain possible explanations.
* Restricting to 36 pre-visible roots, pre-only erasure yields 61.99% when the target is erased versus 81.59% when retained. Under both-phase erasure those numbers reverse to 72.55% versus 66.29%. Each injection receives equal weight in each arm. The fixed subset size couples the target and other deletions. This contrast cannot identify the causal effect of an individual target trace.

| Target | Eligible | Visible in pre trace | Pre trace removed by fixed rule |
|---|---:|---:|---:|
| Auth | 6 | 3 | 3 |
| Order | 2 | 2 | 2 |
| Route | 13 | 13 | 13 |
| Train | 8 | 8 | 8 |
| Travel | 10 | 10 | 0 |

The original intervention hit 26/36 visible targets. It systematically spared Travel here. A fixed service outage can represent a persistent instrumentation problem. It cannot estimate mean performance under uniformly random outages by itself.

## What can the ranking exploit when visibility is fixed?

Within each injection, partition all candidates by the six observed service-stream indicators (M/L/T before and during). Exchange complete histories within those groups. Move both trace edge endpoints under the same service permutation. In the joint row the exact expected hit probability is the share of possible target positions that would rank strictly first. Independent rows preserve each modality's marginal content and mask, while breaking assignments. These artificial substitutions are diagnostic. They need not represent physically realizable incidents.

| AC@1, percent | FULL | ADD | Plain C concat | Augmented C concat | Plain H concat |
|---|---:|---:|---:|---:|---:|
| Unmodified | 92.50 | 85.00 | 90.00 | 90.00 | 82.50 |
| All streams move jointly, exact | 73.02 | 67.18 | 74.55 | 72.18 | 67.87 |
| Metrics reassigned | 61.88 | 67.40 | 68.16 | 66.70 | 67.68 |
| Logs reassigned | 92.01 | 85.75 | 88.66 | 86.22 | 82.50 |
| Trace and graph reassigned | 80.82 | 86.53 | 86.52 | 90.03 | 82.50 |
| Three independent assignments | 62.22 | 67.18 | 70.01 | 67.26 | 67.69 |

In 28/39 cases the true root is alone in its mask group. A model constrained to identical scores within equal masks could at best get 28/40 under worst-tie scoring if an oracle always supplied the correct group. Its optimistic random-tie counterpart is 75.52%. The actual MM09 mask-only control got 27/40. These bounds apply to six-bit presence alone, without identity, other features or deterministic identity tie-breaking.

In the remaining 11 cases FULL has 10 hits, falling to 2.21 expected hits under joint relabeling. The expected counts of changed root assignments per draw are 8.81 for metrics, 8.74 for logs and 8.88 for traces. FULL loses 30.63 points from metric reassignment, 11.68 from trace reassignment and 0.49 from log reassignment. The log contrast's four-block interval spans −0.27 to +1.25 points. Weak sensitivity to reassignable log counts cannot rule out utility of log presence, text, or cases with no exchangeable donor. An unchanged root can still lose rank when another service moves.

## Fairness of the external comparison

The [support audit](MM11_INPUTS.json) verified that the 15-row stride adapter reproduces the intended 24 metric bins. All 39 targets have metric data. For 36 targets the trace columns exist before the fault, then all active values are absent. The other three have no target trace columns at all. The pinned code forward-fills and then zero-fills traces in [TORAI](https://github.com/phamquiluan/RCAEval/blob/eeadab4f797ed7a0012958fb86f0e4af621ddba6/RCAEval/e2e/torai.py#L99-L110), [MS-BARO](https://github.com/phamquiluan/RCAEval/blob/eeadab4f797ed7a0012958fb86f0e4af621ddba6/RCAEval/e2e/baro.py#L94-L105) and [EASE](https://github.com/ss2lyf/EASE-RCA/blob/de07ed3a1bea226937088b8041aa6c7af5730c94/RCAEval/RCAEval/e2e/ease.py#L438-L439). Replaying just that preprocessing carries the last pre value through every active bin for all 36, including duration. All 36 target error series become constant across the entire pair.

The official adapters receive error and duration but no explicit trace count, disappearance flag or graph. The learned models have access to additional representations derived from the same snapshots. This is a matched episode comparison with unequal feature interfaces. It does not isolate algorithm quality or explain all external failures. No external method was rerun or altered. Older scores remain intact.

## Scope of the potential contribution

[ARMOR §5.1.3 and robustness experiments](https://arxiv.org/html/2603.25538v3) already examine whole modalities, channel and element masking with repeated random masks. [TORAI](https://arxiv.org/abs/2604.13522) treats trace blind spots. [Fang et al.](https://arxiv.org/abs/2510.04711) identify propagation and benchmark shortcuts. [Molnar et al.](https://doi.org/10.1007/s10618-022-00901-9) establish conditional subgroup permutation methods. Neither repeated masks, conditional permutation nor benchmark criticism alone is new. The narrow empirical observation is that on this failure campaign the identity and phase of lost services change the comparison against equally augmented fusion. A targeted search did not establish priority for this combination. These data cannot demonstrate a general mechanism or prove novelty.

**Decision.** Preserve the negative algorithm decision. The newly evidenced concern is how outage placement affects robustness rankings. Confirmation requires untouched evidence with target visibility during failure and variation across fault mechanisms. This campaign has no such observed active-target stratum in development. Do not repurpose spent validation or open the protected test.

## Replay

Run from repository root. Offline verification uses only committed results, NumPy and the standard library. Rows of MM11_HITS are ordered by index 21–60, then 2_C_FULL, 2_C_ADD, 1_C_CONCAT, 2_C_CONCAT and 1_H_CONCAT, then draw. Storage is NumPy big-bit-order packbits in C order compressed with zlib and base64. MM11_LEDGER stores incident counts and exact joint expectations. MM11_SUMMARY contains all conditional means, intervals and Monte Carlo errors. Intervals resample four contiguous blocks with replacement 10000 times, seed 20261216. Few blocks, repeated targets, shared expanding training prefixes and a known prior outcome restrict interpretation to exploratory within-cohort evidence.

```bash
python -m scripts.audits.mm11_verify
python -m unittest discover -s tests -p 'test_mm11.py'
```

For exact CPU reconstruction use the versions and [archive](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49723469246/artifacts/16964888855) in [MM09_10_REPLAY.md](MM09_10_REPLAY.md). D needs only pin.zip, shard-0.zip through shard-11.zip and results/round1.json plus results/round2.json. No validation member is required. Both original and independently replayed ledger SHA256 pairs are accepted, each with exact model hashes and rank checks. The archive has finite retention. Summary verification remains possible after expiry.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
python -m scripts.audits.mm11 "$D" mm11-replay
python -m scripts.audits.mm11_inputs "$D" > mm11-replay/inputs.json
cmp mm11-replay/summary.json docs/research/MM11_SUMMARY.json
cmp mm11-replay/inputs.json docs/research/MM11_INPUTS.json
```

[GitHub Actions check](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49752934352), job 153268535254, commit 275506dfa89bd63b743e66ff673fd5dcdd4f96ea. All 23 tests and offline ledger checks passed. Committed summary SHA256 30ca1320d56e8bd562584daf9840b51d1889e23371461f8360e28baca628839d.
