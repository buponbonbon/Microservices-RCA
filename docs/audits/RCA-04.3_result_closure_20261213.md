# RCA-04.3 — Result closure and C+ feasibility decision
Date: 2026-12-13. Executed commit 41276d9e903968371c6c0b81a36d52a5d7fec173. Run https://github.com/buponbonbon/Microservices-RCA/actions/runs/49118144246 SUCCESS. Artifact 16678807357, 165064 bytes, SHA256 1fb59f396a298338d9e276ad67e45222e5d0596a428c0b5a28083bf6b801bdba; independently downloaded and digest checked. Expires 2026-12-27. Retain ZIP separately; this report preserves key summaries, not entire ledger. 8 targeted/84 full tests passed; 12/12 rank-prefix checks passed. 18,000 unique case/detector/backend/deadline/arm records, 200 cases (150 train, 50 reused validation), 40 scenario clusters, 0 test cases evaluated, 0 execution failure rows, 0 censored rows. All 200 data.csv. Pinned upstream 3c3e25f3f50a511beb777117b63ead4acb8fdf5a. Replay wall 19m13.91s, max RSS 683720 KiB, offline runner only. Scientific HOLD.

## Primary exploratory endpoint: 120s, full cohort
| Detector/backend | H | O | G | A | P |
|---|---:|---:|---:|---:|---:|
| legacy / nsigma |64.5|74|74|65.5|23.5|
| legacy / robust_mad |66.5|72.5|72.5|53.5|28.5|
| legacy / baro_upstream |37.5|51|50.5|42.5|18|
| STD / nsigma |64.5|74|64.5|54|37.5|
| STD / robust_mad |66.5|72.5|62|52|45|
| STD / baro_upstream |37.5|51|40.5|37|25|
All percentages are successful reference diagnosis (H/O/G/A) or valid scheduled commit (P), divided by all 200 incidents. H is hindsight reference, not actual by-deadline performance. O/G/A are controlled oracle-clock audit arms, not deployable. P is one-shot A+30s, zero compute-delay assumption. No rearm.

STD O-A gaps: nsigma +20pp (descriptive clustered 95% CI 12.5..27.5), robust_mad +20.5pp (13..27.5), baro +14pp (6..22.5). O-G availability component +9.5/+10.5/+10.5pp; G-A anchor component +10.5/+10/+3.5pp (BARO CI -1.5..9). Signed telescoping description for this order, not causally identified or generally order invariant. Full-record H is worse than deadline O for all three (9.5/6/13.5pp); hindsight is not an upper bound.
STD P robust_mad: 90 correct, 33 wrong, 47 premature commits, 30 no alert by deadline; valid-commit conditional 90/123=73.17% versus full cohort 45%, 28.17pp gap. Legacy P robust_mad: 57/78=73.08% conditional vs 28.5% overall, 119 premature, 3 no alert. Conditional denominator excludes premature commitments by definition; not the same estimand, not fraud. Improvement in detector does not imply higher localization in all controlled arms.

## Heterogeneity
STD O/A/P (percent; 100 per system):
| Backend | OB | SS |
|---|---|---|
| nsigma |79/42/15|69/66/60|
| robust_mad |78/34/23|67/70/67|
| baro |78/48/21|24/26/29|
OB O-A declines 30..44pp; SS O-A +3/-3/-2pp. P vs O different scheduling/available information. No claim of a universal positive bias. Train/validation O-A pp: nsigma 17.33/28, robust_mad 20/22, baro 9.33/28. Reused validation is development, not independent confirmation. All RE1 raw data.csv, not the published simple_data.csv leaderboard. BARO uses official localization function with adapted service aggregation and preprocessing; no official BOCPD pipeline; no SOTA comparison claim.
11 strict point-estimate rank reversals across predeclared comparisons, all nsigma vs robust_mad; none meet frozen 120s >=5pp on both sides. Example STD O vs P: +1.5pp (CI -3.5..6.5), -7.5pp (CI -15..-0.5). No established robust reversal. Exploratory gap_screen TRUE, reversal_screen FALSE, exploratory_signal REVIEW. No multiplicity-adjusted confirmatory inference.

## Decision
RCA-04.3 empirical execution COMPLETE. C+ conditional GO for next bounded feasibility/novelty validation, NOT publication-ready or scientific PASS. Focus candidate contribution on whole-cohort deadline-aware evaluation, decomposition of alert availability/anchor and heterogeneous effects; demote reversal to secondary hypothesis. Do not claim basic conditional probability identity or generic oracle timing sensitivity as novel. A remains HOLD, B secondary, C broad standalone NO-GO, RCA-06 Plan A integration and RCA-07 remain HOLD. No new detector tuning. Next proposed RCA-04.4: (1) audit strongest prior art (BARO/Eadro and benchmark code) for exact overlap including denominators and timing; (2) verify metadata/schema and rights of candidate independent reduced FSE artifact and RE1-TT, without evaluating outcomes, only acquire if authorized; (3) resolve baseline/data variant and official detector compatibility, prospectively freeze meaningful effect and independent protocol; if not feasible or gap already covered, stop C+ and reassess B/E/D. No new datasets, no test use, no main merge, no author approval inferred, no Codex required.
