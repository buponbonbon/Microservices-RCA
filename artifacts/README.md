# Artifacts Directory

This folder stores small, transparent, version-controlled research outputs:
- `manifests/`: Dataset version, SHA-256 checksums, cohort counts, and failed/skipped case logs.
- `pilots/`: Small JSON/CSV summary tables and paired bootstrap results from verified runs.
- `traces/`: Example JSON/CSV decision traces from the replay CLI.

Large intermediate caches, full raw predictions, and binary artifacts must go under `artifacts/runs/` or `artifacts/cache/` (gitignored).
