# MM09B round 1 • 16 December 2026

CPU, one thread per process, 300 fits, four chronological expanding folds. 3393 ledger entries including no-fit, 39 evaluated / 40 planned queries accounted for in every regime. No coverage rescoring. SHA256 round1.json d67a7a74f157c1b9cc0584973b128fb9eb3aadb97abcb4c52869eb77efa24b7c, EASE ledger 1e457b3973ce3cf58f80dae2e41b5fc7dc9d0b2da20df0869cf2214a6028ae88. 14 tests passed. Python 3.12.16, NumPy 2.3.5, sklearn 1.8.0, SciPy 1.17.0, pandas 2.2.3.

| Top-1 hits / 40 | Clean | Log loss | Half trace outage |
|---|---:|---:|---:|
| Conditional FULL |37|36|22|
| Same minus excess × evidence interactions |36|34|19|
| Conditional concatenation |36|34|17|
| Conditional trace |35|35|10|
| Conditional metrics |23|23|23|
| Conditional masks only |27|2|9|
| Conditional pre only |8|6|5|
| Boosted concat |33|28|21|
| Boosted REV |30|29|25|
| EASE adapted |0|0|0|

FULL gains one net top rank over concat (26 and 58 win, 32 loses). The ADD difference is one case (58). Root trace absent during all 39 observed development faults, often after being present before. Availability alone is predictive. No inference to telemetry loss independent of the fault. Losing half the trace services cuts FULL below metrics and REV. EASE returned 41 candidates for all 117 calls. Empty pre-log columns produced NumPy warnings, internal null handling retained. Scores apply only to the short five-second-bin adapter. Round 2 is the prespecified erasure augmentation, not a new grid.
