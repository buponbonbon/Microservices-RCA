# Benchmark & Data Audit

**Last updated:** 2026-11-28  
**Status:** Initialized from research decision plan — empirical verification in progress (Step 2 & Step 3).

---

## 1. Primary RCA Benchmarks (Plans A / B / C)

| Benchmark | Primary Sources | Expected Scope | Audit Status | Key Items to Verify |
|---|---|---|---|---|
| **RCAEval** | [GitHub](https://github.com/phamquiluan/RCAEval) · [Zenodo 14590730](https://zenodo.org/records/14590730) · [HuggingFace](https://huggingface.co/datasets/phamquiluan/RCAEval) · [arXiv:2412.17015](https://arxiv.org/abs/2412.17015) | Reported: 735 failure cases across Online Boutique, Sock Shop, Train Ticket; 11 fault types | `[PENDING]` | Exact repo commit/tag, dataset license, file sizes & checksums, suite modality breakdown, `event_time` vs `arrival_time` availability, `fault_injection_time` metadata schema, candidate service list completeness, runnable baselines |
| **AnoMod** | [GitHub](https://github.com/EvoTestOps/AnoMod) · [arXiv:2601.22881](https://arxiv.org/abs/2601.22881) | Reported: multi-source logs/metrics/traces | `[PENDING]` | Schema compatibility, exact case count, oracle label granularity, license, download size |
| **Fault Propagation-Aware Benchmark (FSE 2026)** | [Project Page](https://operationspai.github.io/revisiting-rca-evaluation/) · [arXiv:2510.04711](https://arxiv.org/abs/2510.04711) · [Zenodo 19494726](https://zenodo.org/records/19494726) · [Zenodo 17105974](https://zenodo.org/records/17105974) | Reported: 1,430 verified cases from 9,152 injections, 25 fault types / 6 categories, hierarchical labels | `[PENDING]` | Which Zenodo record holds actual data, total archive size, license, service-level vs code-level label mapping, timestamps |

## 2. Contingency Benchmarks (Plans D & E — 20% W1–W2 Audit)

| Benchmark | Plan | Primary Sources | Audit Status | Key Items to Verify |
|---|---|---|---|---|
| **Alshammari et al. Flaky Failure Logs** | Plan D | [Zenodo 10531160](https://doi.org/10.5281/zenodo.10531160) · [GitHub](https://github.com/AlshammariA/FailureLogClassifiers) | `[PENDING]` | True-failure generation (PIT mutation vs real regressions), duplicate/near-duplicate clusters, project/test split feasibility, overlap with [Zenodo 23645351](https://zenodo.org/records/23645351) |
| **IDoFT** | Plan D | [GitHub](https://github.com/TestingResearchIllinois/idoft) | `[PENDING]` | Whether usable true-failure log pairs exist |
| **Defects4J + Existing FL Data** | Plan E | [Defects4J](https://github.com/rjust/defects4j) · [fault-localization-data](https://bitbucket.org/rjust/fault-localization-data) | `[PENDING]` | Direct downloadability of precomputed coverage matrices, bug count, method/class ground-truth mapping, test timestamps (pre-fix vs post-fix), license |
| **BugsInPy** | Plan E | [GitHub](https://github.com/soarsmu/BugsInPy) · [arXiv:2401.15481](https://arxiv.org/abs/2401.15481) | `[PENDING]` | Precomputed spectra availability vs execution cost |

## 3. Data Contract Compliance Checklist

Before any benchmark enters experiments, all items below must pass and be recorded in `artifacts/manifests/`:
- [ ] Dataset version / git commit / DOI pinned
- [ ] Local SHA-256 checksum verified
- [ ] License checked and compatible with research/artifact release
- [ ] Incident independence verified (`case_id`, `system_id`, `fault_family`)
- [ ] Timestamp semantics verified (`event_time`, `arrival_time` presence/absence, `fault_injection_time`, timezone/units)
- [ ] Ground truth granularity isolated (service-level vs code-level never mixed)
- [ ] Failed/corrupted cases logged explicitly (never silently dropped)
