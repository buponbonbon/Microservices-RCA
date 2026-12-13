# RCA-04.1 — Evidence review and bounded recovery (2026-12-13)

Source RCA-04 run 49105864262, commit 438d1c80dec89fdd5bc513e31c494cd4a84bd972, artifact 16673345217 SHA256 1116b24bc96b873681fa950d7605b5667f5048a67e2d574d01247330be6dccdc (downloaded and verified). 11 targeted / 69 full tests passed. Eight real-prefix checks passed. Engineering HOLD; scientific HOLD. 150 train, 50 validation, zero test cases evaluated.

## Original train evidence (counts early/timely/late/missed; exact=0)
| Candidate | All (150) | OB (75) | SS (75) |
|---|---|---|---|
| legacy |91/56/0/3|44/28/0/3|47/28/0/0|
| std-all_non_total-6-3 |39/91/3/17|30/25/3/17|9/66/0/0|
| std-all_non_total-8-5 |3/60/3/84|1/11/1/62|2/49/2/22|
| std-service-6-3 |36/94/3/17|30/25/3/17|6/69/0/0|
| std-service-8-5 |3/59/3/85|1/11/1/62|2/48/2/23|
| std-service-10-8 |2/24/1/123|1/0/1/73|1/24/0/50|
| iqr-service-6-3 |70/75/1/4|47/23/1/4|23/52/0/0|
| iqr-service-8-5 |48/88/2/12|38/23/2/12|10/65/0/0|

None meets unchanged per-system criteria. Selected std-service-6-3 is exploratory only. Filtering host metrics reduces SS early triggers by 3 without changing OB outcomes relative to std-all-6-3. IQR increases early alerts; higher thresholds/persistence trade early errors for missed events. No claim of independent threshold/persistence effects because both vary together.

## Selected candidate by fault family (early/timely/late/missed)
| System/family | Train (15) | Validation (5) |
|---|---|---|
| OB cpu |12/2/1/0|3/0/1/1|
| OB mem |11/4/0/0|5/0/0/0|
| OB disk |5/3/2/5|0/5/0/0|
| OB delay |1/11/0/3|0/1/0/4|
| OB loss |1/5/0/9|1/0/0/4|
| SS cpu |0/15/0/0|0/5/0/0|
| SS mem |2/13/0/0|0/5/0/0|
| SS disk |2/13/0/0|1/4/0/0|
| SS delay |1/14/0/0|1/4/0/0|
| SS loss |1/14/0/0|2/3/0/0|

Validation selected 13 early, 27 timely, 1 late, 9 missed; legacy 32 early,18 timely,0 late,0 missed. OB 9/6/1/9, SS 4/21/0/0. Each validation system/family cell is one scenario with five repeats, not five independent scenarios. Hypotheses: normal variability in CPU/mem, weak or transient network signals, rolling adaptation, correlated metric multiplicity, and heterogeneous scales. Not established mechanisms until telemetry diagnostics.

## Focused prior art (abstract/official landing pages, not exhaustive full-text novelty review)
- BARO, FSE 2024, DOI 10.1145/3660805, https://2024.esec-fse.org/details/fse-2024-research-papers/81/BARO-Robust-Root-Cause-Analysis-for-Microservices-via-Multivariate-Bayesian-Online-C : multivariate Bayesian online change detection + robust RCA already exists; using change points is not novelty. Official artifact https://zenodo.org/records/11046533; reproduction artifact https://zenodo.org/records/20945515. Audit upstream implementation for prefix-only behavior before treating as comparator; not executed here.
- Hoga 2017, DOI 10.1016/j.jmva.2016.12.003, https://www.sciencedirect.com/science/article/pii/S0047259X16302342 : online multivariate CUSUM; motivates cumulative evidence, not a claim of new detector or theoretical false alarm guarantee.
- Siffer et al. KDD 2017, DOI 10.1145/3097983.3098144, https://kdd.org/kdd2017/papers/view/anomaly-detection-in-streams-with-extreme-value-theory : SPOT streaming tail adaptation; univariate, needs multiplicity/serial dependence handling for this task.
- RCAEval benchmark https://github.com/phamquiluan/RCAEval : baseline benchmark; do not claim new dataset.
- FSE 2026 Rethinking the Evaluation of Microservice RCA with a Fault Propagation-Aware Benchmark https://operationspai.github.io/revisiting-rca-evaluation/ : prior audit of injection, topology and telemetry signal patterns; Plan C broad benchmark critique not novel.
- Too Many Cooks, ISSRE 2025, https://dblp.uni-trier.de/db/conf/issre/issre2025.html : multi-source failure diagnosis already studied; Plan B modality count alone insufficient.

## Frozen recovery protocol (before execution)
Keep RCA-04 screen unchanged: each system early <=25%, timely >=50% within 120s; strictly fewer early and no fewer timely overall than legacy; retain all cases. No test case telemetry/labels read by recovery. Previously inspected validation is reused development evidence, never an independent confirmation. Train 150 only for selection; compare one frozen candidate on 50 development-validation cases only if train passes. If no candidate meets train, HOLD without extra validation. No additional tuning after this bounded round.

Diagnostics: use original selected detector on 200 development incidents; offline pre-injection and first 120s post-injection metric distributions (missingness, median, std, IQR, standardized median shift, pre/post score exceedance, first-alert triggering metric suffixes), aggregate by system/family/metric suffix; denominators and valid counts explicit. Oracle only for diagnostic slicing after causal scores computed, never detector feature. Do not infer metric type from monotonicity. No raw telemetry output. Associations not causal proof.

Recovery candidates: directional per-metric CUSUM of signed standardized residuals; 120-sample trailing nonoverlapping baseline or first 120-sample frozen reference (no oracle), trailing median 5, mean/std scale floor as in RCA-04; k/h pairs (1.0,12), (1.5,20), require 2 metric accumulators crossing at same sample or one for sensitivity arm. Six fixed variants: rolling-1-12-two, rolling-1.5-20-two, fixed-1-12-two, fixed-1.5-20-two, rolling-1.5-20-one, fixed-1.5-20-one. Reset each accumulator when its evidence missing; no rearm after first alert. Frozen reference is a technical warmup, not guaranteed clean in deployment. CUSUM-inspired exploratory comparator, not faithful Hoga implementation or novel algorithm. Selection same RCA-04 criterion/ranking. No test use, no RE2/RE3, no new manual data. Verify positive/negative controls and future mutation/truncation/delay. Results may be negative.

## Decision framework
Plan A remains HOLD unless detector screen passes and subsequent corrected end-to-end pilot shows useful policy trade-off. Plan C is the leading conditional fallback: decompose alert availability, pre-injection anchoring, post-injection delay and no-alert attrition on identical cohort; oracle-only is reference, not deployable competitor. Plan B secondary: horizon limits under explicitly fixed anchor and grouped scenario evaluation; distinguish from modality/benchmark prior art. Neither is approved or proven novel. If bounded recovery fails, prioritize focused Plan C/B claim validation rather than endless tuning. Full prior-art matrix and independent compatible cohort still required; respect original six-week hard decision, D/E if all fail. No automatic final pivot, no scientific gate PASS, no main merge.
