# Risk Register

**Last updated:** 2026-11-28

| ID | Category | Risk Description | Likelihood | Impact | Mitigation / Contingency Trigger | Status |
|---|---|---|---|---|---|---|
| **R1** | Novelty | Overlap with BARO (2024), EASE-RCA (2026), FSE 2026 benchmark, LLM Trajectory study (2026), or queued papers (MRCA, MicroIRC, TORAI, MHP-RCA, CARE, VerifyOps/VerifyRCA, Trustworthy RCA, Too Many Cooks) | High | Critical | Complete claim-by-claim `literature_matrix.csv` in W1 before locking novelty; differentiate protocol/sequential decision policy or pivot to B/C/D/E | Open |
| **R2** | Data / Oracle | Missing `arrival_time` in RCAEval / FSE benchmarks; inability to distinguish ingestion delay from event time | High | High | Explicitly check timestamps in W1 audit; bound claims to event-time replay or parameterized delay simulation; drop temporal framing if event timestamps are invalid | Open |
| **R3** | Data / Oracle | Fault-injection labels vs. true causal validity; missing candidate services or corrupted files | Medium | High | Audit labels & failure logs in W1–W2; log failed cases explicitly; verify label consistency via automated tests | Open |
| **R4** | Compute / Storage | Limited free disk on `D:` (~28.8 GB) and VRAM (RTX 3050 6 GB) | Medium | Medium | Audit sizes before download; start with small RCAEval subset; prefer CPU-friendly statistical/graph baselines first; exclude raw data from Git | Active |
| **R5** | Methodological | Window-level leakage or `fault_injection_time` leakage inflating early-RCA scores | Medium | Critical | Enforce `tests/` suite checking zero incident overlap and zero future/oracle data access before every pilot run | Mitigating |
| **R6** | Fallback D | Plan D overlaps closely with 2026 selective dismissal artifact (Zenodo 23645351) and relies on PIT mutations | High | Medium | Inspect Zenodo 23645351 in W1–W2 (20% budget); trigger No-Go for D if novelty is already occupied | Open |
| **R7** | Fallback E | Plan E overlaps with MSR 2025, FSE 2026, Context-Switching 2026, MADAG 2023; coverage matrices might be unavailable/hard to run | Medium | Medium | Verify `fault-localization-data` download & paper overlap in W1–W2 | Open |
| **R8** | Publication | Journal lacks verified 3-year consecutive SJR Q1 (`Software`) or hides mandatory fees | Medium | High | Verify SJR & official publisher fee pages with dated snapshots in `docs/journal_verification.md` | Open |
