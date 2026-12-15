# MM-03D · first enlarged-cohort round

Development only. Pilot groups are always fit-only. Cycle remaining group hashes within system across five folds (offsets OB 0, SS 2, TT 3). All three repeats stay together. Equal incident weight with clean-only training. Fixed seeds 17,29,43. Report ensemble of seed scores and individual seed ranks. Primary screen on all 57 out-of-fold cases. Additional 39-case subset excludes six prior smoke groups. Raw paths are never fed to estimators.

1. M, L and T separate listwise experts (three configurations).
2. CONCAT concatenated listwise linear and boosted-tree CONCAT (two controls). The latter uses 60 iterations, depth 3, 0.08 learning rate, L2 1, no early stopping, balanced positive/negative mass per incident.
3. TIME uses temporal coordinates only. STATIC learns constant mixing and QUALITY learns from observed service fraction and concentration only.
4. LOCAL adds candidate-specific peak disagreement, early evidence relative to peers and temporal disagreement weighted by local activity. Main model L2 .01 and one sensitivity at .003. Compare the former directly to QUALITY. Shared listwise loss with ridge regularization. Mask absent channels. Compare on all regimes without refitting.
5. RAW adds sanitized log event and trace duration changes, plus unsigned summaries of adjacent edge changes. DIRECTED additionally separates incoming from outgoing duration and call-count shifts. Same LOCAL gate, same clean incidents, clean-only incremental study. Exclude unreliable status fields. No comparison of extra sources as a matched win.

Twelve total, seeds and folds are repetitions. Pessimistic ranks, failures zero credit. Bootstrap 10,000 resamples of whole scenario groups within system at seed 20261215. Corruptions are repeated measures. Report one paired stress average per incident. No validation/test. No use of historical LP oracle.
