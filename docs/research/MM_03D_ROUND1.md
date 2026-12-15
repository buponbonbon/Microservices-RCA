# MM-03D · first round and final revision freeze

Executed on verified strict cohort. Nine tests passed including finite-difference gradient, missing masks, edge reversal and pessimistic ties. 180 successful fits, 2,964 ensemble rankings, no seed rank variation. Python 3.12, NumPy 2.3.5, SciPy 1.17.0, sklearn 1.8.0. Wall 22.23 s, process CPU 23.58 s including import and verification, 278168 KiB max RSS. Private rankers.json SHA256 a2d1699dc9e92179020c655b8b4f7230e8281bd42f0ab24488d2a1dfe0e15cc2 (includes timings). Rebuild via checkpoint. Local gates actually change across candidates (max range .41737). No large-encoder fine-tuning given 49 groups and unresolved textual provenance.

| Hit count /57 | Clean | Log loss | Trace half | Delay | Conflict |
|---|---:|---:|---:|---:|---:|
| TORAI |47|49|51|46|49|
| MS_BARO |45|45|45|45|45|
| M |49|49|49|49|49|
| L |10|0|10|6|0|
| T |18|18|20|18|18|
| CONCAT |47|47|48|44|45|
| BOOST |53|51|53|53|50|
| TIME |38|42|41|40|41|
| STATIC |48|48|49|48|48|
| QUALITY |48|48|49|48|48|
| LOCAL |47|48|51|47|46|
| LOCAL003 |51|50|46|51|50|
| RAW |47| | | | |
| DIRECTED |52| | | | |

Primary LOCAL failed. TT clean M, BOOST and TORAI all 15/15, LOCAL 13/15, both errors are repeats of the same train-service delay. Raw direction increment +5 net clean versus RAW, still below BOOST with more inputs. Edge orientation can proxy service identity or degree. BOOST's clean misses are three loss cases and one delay. Stress average versus TORAI +12/228, just above screen, includes one failed TORAI call. Do not treat an off-the-shelf tree as proposed novelty. SS has no traces. No loss cases evaluated for TT.

## Final revision before any second-round fit

Test whether candidate-level temporal agreement can rescue a boosted model beyond its backbone. Use the same 60 depth-3 trees, grouped folds, seeds and weight budget. Compare M, ML, MT tree ablations to existing BOOST. Add candidate-local leave-one-modality-out changes in leader margin and trajectory agreement. A local margin drop attributes how much a candidate depends on a channel, while a lagged contrast compares the candidate's early channel activity to the strongest rival's later activity and the reverse. No causal claim. Use those terms jointly (REV), remove lag (MARGIN), remove margin (LAG) and zero the entire increment (BOOST). Train these on clean inputs. Additionally compare identical uniform five-regime augmentation, fixed total incident weights (AUG, AUG_REV), as secondary stress-aware controls. No case-derived corruption seeds, no test tuning. Nine configurations, same predeclared endpoints, REV primary against BOOST plus individual deletions. A simple baseline win alone is insufficient. No third round or use of validation to rescue an unfavorable outcome.
