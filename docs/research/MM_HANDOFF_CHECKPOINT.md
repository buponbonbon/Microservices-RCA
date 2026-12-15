# Multimodal RCA checkpoint · research/mm-restart · 2026-12-15

MM-03C · cohort verified, Codex executing

Verified MM01 run 49449023260 archive 16837696255 by digest and CRC. Direct enumeration 147 RE2 train cases in 49 groups. See [protocol](docs/research/MM_03C_PROTOCOL.md). No active run at handoff HEAD a9ac1fa, latest five branch runs complete. No new model score. DOT monitor only.

No pending job. Recount with `gh api repos/buponbonbon/Microservices-RCA/actions/artifacts/16837696255/zip > manifest.zip && unzip -p manifest.zip mm01/manifest.json | jq '[.split_manifest[] | select(.split=="train" and (.dataset|startswith("RE2-")))] | group_by(.dataset) | map(length)'`. Next launch MM03C train-only extraction. Both model rounds remain.

Prior verified run 49480788853, artifact 16850743661. Preserve all historical negatives. No test or original validation access. Do not duplicate live jobs. See MM_CODEX_CONTINUOUS_HANDOFF_20261215.md.
