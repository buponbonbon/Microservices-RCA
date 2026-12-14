# MM status — 2026-12-14

- Scope: mandatory multimodal Microservice RCA; original Q1/APC=0 objective.
- MM-00 scope reset: COMPLETE, prior results archived. See docs/research/MM_RESTART_PLAN.md.
- MM-01: RUNNING — real dataset smoke, pinned source revision at acquisition, group split manifest, six training-only cases (two per RE2 system), inspect metric/log/trace features. No training or measured SOTA results yet. Script scripts/audits/mm_01_data_smoke.py, workflow .github/workflows/mm-01-data.yml.
- Active Actions run: https://github.com/buponbonbon/Microservices-RCA/actions/runs/49313000297 (executed commit 2c9a90369cafc7d6cd419b20b36a0242980ec0c0). Inspect job and artifact before any new launch. If failed, fix actual cause without changing scope or selecting by outcomes.
- MM-02–05: pending. Next after successful smoke: validate full sample service/time mapping; reproduce TORAI/multisource BARO and strongest feasible comparable baselines; no result claim until actual evidence.
- No held-out telemetry downloaded by design, no main changes. Prior PORT-01 negative/positive results retained.
- Recurring research task created to progress from HEAD, avoid duplicate jobs and write results. GPU/local machine availability unverified; use CPU first.
