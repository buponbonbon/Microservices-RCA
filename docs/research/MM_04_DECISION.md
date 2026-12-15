# MM-04 · development decision, 2026-12-15

**Limited validation justified. No test release, novelty verdict or SOTA claim.** The frozen point screen against TORAI passed even with the single unsupported development call credited as correct. Ablations are positive but fragile. Use one fixed validation check to determine whether the contribution persists beyond a single loss incident. No hyperparameter decisions from validation.

| Model | Clean AC@1 | Clean AC@3 | Clean MRR | Stressed AC@1 | Stressed AC@3 | Stressed MRR |
|---|---:|---:|---:|---:|---:|---:|
| REV |54/57|57/57|.96784|212/228|228/228|.96126|
| TORAI |47/57|57/57|.90351|195/228|226/228|.91949|
| MS_BARO |45/57|55/57|.88509|180/228|220/228|.88509|
| Boosted metrics + logs |53/57|57/57|.96491|210/228|227/228|.95577|
| Boosted metrics |52/57|56/57|.94795|208/228|224/228|.94795|

- AC@1 versus TORAI clean +12.28 pp (7 gains, 0 losses, group bootstrap 95% interval +3.51 to +21.05), equal-stress +7.46 pp (22 gains, 5 losses, +1.75 to +13.60). Common 227 successful stressed calls +7.05 pp, conservative +7.02 pp. On 39 non-smoke cases +8.97 pp under stress. TORAI/MS_BARO calls over the 57 cases took 205.10/39.47 seconds. This includes function execution and copying and excludes download. Do not compare directly to offline training seconds.
- All net clean benefit over TORAI is in Online Boutique (25 vs 18/27). SS 14 vs 14/15, TT 15 vs 15/15. TT lacks loss and socket in the internal evaluation. The three deterministic seeds do not create additional observations. Group intervals are conditional on trained folds and selection, not confirmatory.
- Increment over BOOST under stress +2.19 pp [0,4.82], versus B_ML or MARGIN +0.88 [0,2.63]. The latter disappears after dropping one group. DIRECTED vs RAW +8.77 pp clean [1.75,17.54], four positive groups, with richer inputs. No evidence that the raw graph version beats the strongest control.
- Exact seed-17 model replay (5 folds, 285 ranks identical). Holding other columns fixed, zeroing margin coordinates removed 3 hits. Zeroing lag coordinates changed two ranks but zero top-one outcomes despite 159 tree splits. Trace block removal cost 3 hits, logs 6, metrics 150. These are feature interventions with dependent blocks held fixed, not independent causal effects or a new search. See MM_04_USAGE.json.
- Both official functions internally sample every 15th metric point. Our preprocessing uses all 240 observations. Equal input frames do not isolate architecture, resolution, training supervision or feature engineering. Compare REV to same-resolution learned controls. Model selection has stopped. No generalization to independent corpora.

Rebuild per-system, fault, condition, availability, cost and paired estimates with mm_04.py. MM_04_METRICS.json is its compact output excluding per-group records. No raw telemetry exported. See MM_04_PRIOR_ART.md.
