# Multimodal RCA checkpoint · research/mm-restart · 2026-12-15

MM-03C · clock audit

Probe 49527356951 completed. One TT log has 146141 rows but 0/0 inside the window, so mask it without offsets. ARMOR v2 MD5 matched, D1/D2 pickle pipeline only. Processed 49526367745 shard 3 failed invalid metric time in one OB case. Reread only this incident under the same 20 MB cap, no timestamp imputation, preserve failures.

Check `gh run list -b research/mm-restart -w mm-03c-clock.yml --limit 1`. For isolated recovery use pinned MM03C environment and `python -m scripts.audits.mm_03c_clock manifest.zip cloud-evidence/mm03c`. Verify all shards before fitting. Both rounds remain.

Prior verified run 49480788853, artifact 16850743661. Preserve all historical negatives. No test or original validation access. Do not duplicate live jobs. See MM_CODEX_CONTINUOUS_HANDOFF_20261215.md.
