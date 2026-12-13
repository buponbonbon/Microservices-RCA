# RCA-04.1 — Result closure and direction recommendation (2026-12-13)

Status: bounded experiment COMPLETE; engineering HOLD; scientific HOLD. No further detector tuning authorized by this report.
Run: https://github.com/buponbonbon/Microservices-RCA/actions/runs/49110373174
Executed commit: a4643c07b9005f5f67064246d67e394351b7fefd.
Artifact 16674701584, 106787 bytes, SHA256 d29fe497cd8dcd141f7c0a7e8e60558b70a5f63caa171e9214986cb943671ec8 independently verified on downloaded ZIP; expires 2026-12-27. Detailed ZIP must be retained separately. This report preserves selected aggregate findings, not full artifact contents.
7 targeted and 76 full tests passed. Four real development invariance cases passed prefix, mutation and fixed-delay checks. Original selected RCA-04 counts reproduced. Diagnostics: 200 development incidents. Recovery: 150 train, 0 validation, 0 test. No candidate met train screen, therefore validation was not used for recovery, as specified.

## CUSUM recovery results
Counts early / timely including exact-at / late / missed, each system n=75.
| Candidate | OB | SS | Overall |
|---|---|---|---|
| rolling-1-12-2 |75/0/0/0|75/0/0/0|150/0/0/0|
| rolling-1.5-20-2 |63/12/0/0|65/10/0/0|128/22/0/0|
| rolling-1.5-20-1 |75/0/0/0|75/0/0/0|150/0/0/0|
| fixed-1-12-2 |75/0/0/0|75/0/0/0|150/0/0/0|
| fixed-1.5-20-2 |66/9/0/0|75/0/0/0|141/9/0/0|
| fixed-1.5-20-1 |75/0/0/0|75/0/0/0|150/0/0/0|

Best by frozen lexicographic order rolling-1.5-20-2 (not feasible): 85.33% early, 14.67% timely (one exact-at). Original STD-service-6-3: 24% early, 62.67% timely overall, but failed per-system screen. All six recovery variants worsen both overall measures relative to original selected STD. This rejects these particular variants, not the entire CUSUM/change-point family.

## Metric diagnostics
Source RCA-04.1_metric_profiles.json, 113 system/family/suffix groups per development partition. Each metric instance is one case-column, not an independent incident. On OB train CPU and memory faults, latency participates in early confirmations in 11/15 incidents in each family (23 confirmation metric-instance hits each). OB validation CPU: latency hits in 3/5 incidents (6 instances); memory: 5/5 (16 instances). Counts are associations at confirmation, not causal attribution or proof that deleting latency will improve results.
OB validation delay and loss: latency-90 median across 50 metric instances of per-instance P95 standardized score pre/post120 = 0.2506/0.3381 and 0.1206/0.3962 respectively; standardized median shifts 0.2180 and 0.1811. Median missingness zero in those groups, not proof all data complete. OB validation disk latency-90 shift 1.2538 and 5/5 timely, versus train 3/15 timely. SS train loss istio-latency-99 P95 median pre/post 0.7130/5.3613. Differences across distinct metric definitions are descriptive, not matched causal comparison. Weak aggregate changes can mask service-specific signal. Five validation repeats per scenario; no independent confirmatory claim.

## Decision recommendation
Stop bounded Plan A detector recovery. Plan A remains HOLD rather than formally rejected for all possible detectors. Prioritize focused Plan C feasibility and novelty audit, with Plan B conditional secondary. Candidate estimand: separate oracle injection reference vs causal alert anchor on identical cohort and backend; explicitly decompose pre-injection windows, post-injection delay and no-alert attrition, and isolate prefix versus hindsight. Do not report only alerted/post-injection cases as overall performance. Need rigorous full-text comparison against BARO and fault propagation-aware benchmark, verified compatible independent open cohort and prospective protocol, before claiming novelty. No new test evaluation, no RE2/RE3 acquisition, no threshold relaxation. RCA-06 generic infrastructure may be reused, but full Plan A-specific integration and RCA-07 remain HOLD until direction review. No final author approval inferred. Respect Week 6 hard go/no-go; evaluate D/E if A/B/C lack novelty or signal.

No main merge; no human annotation, paid resources or Codex task introduced. Local inventory report still not independently available.
