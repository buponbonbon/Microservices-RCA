# Multimodal RCA checkpoint · research/mm-restart · 2026-12-15

MM-05 · frozen before validation

Training-only 21 model digests reproduced byte-for-byte. No holdout telemetry accessed yet. See MM_05_PROTOCOL.md. Selection budget zero.

After verified training artifacts, `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python -m scripts.audits.mm_05_freeze evidence locked && cmp locked/freeze.json docs/research/MM_05_FREEZE.json`. Next run validation-only workflow once. No test unless all conditions pass.

Prior verified run 49480788853, artifact 16850743661. Preserve all historical negatives. No test or original validation access. Do not duplicate live jobs. See MM_CODEX_CONTINUOUS_HANDOFF_20261215.md.
