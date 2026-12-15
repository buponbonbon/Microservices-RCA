# Multimodal RCA checkpoint · research/mm-restart · 2026-12-15

MM-03C · selective TT recovery

Raw run 49526612966 failed on strict JSON nonfinite at first TT row in six jobs. All seven ZIPs CRC and digest verified, retain 102 OB/SS rows. Shard 3 success. Recovery restricts to 45 TT rows, records nulls and counts, forces double log duration. Processed 49526367745 still active. Six local tests passed.

Use `gh run download 49526612966 -D raw-original` and `gh run list -w mm-03c-raw.yml -b research/mm-restart --limit 1`. Merge disjoint IDs only, inspect missingness before any fit. Code at 63629ef for OB/SS. Both rounds remain.

Prior verified run 49480788853, artifact 16850743661. Preserve all historical negatives. No test or original validation access. Do not duplicate live jobs. See MM_CODEX_CONTINUOUS_HANDOFF_20261215.md.
