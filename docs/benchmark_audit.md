# Benchmark & Data Audit

**Last audited:** 2026-11-28  
**Verification snapshots:** [public_metadata_snapshot.json](../artifacts/manifests/public_metadata_snapshot.json) · [extra_audit_details.json](../artifacts/manifests/extra_audit_details.json)  
**Local Disk Constraint:** `D:\` has **28.79 GB** free (`C:\` has 158.03 GB free); GPU is NVIDIA RTX 3050 Laptop (6 GB VRAM). Raw datasets must stay in `data/raw/` (gitignored).

---

## 1. Primary RCA Benchmarks (Plans A / B / C)

### 1.1 RCAEval (`phamquiluan/RCAEval`) — PRIMARY
- **Pinned References (2026-11-28):**
  - GitHub: `phamquiluan/RCAEval` @ `3c3e25f3f50a511beb777117b63ead4acb8fdf5a` (License: **MIT**)
  - Zenodo: `10.5281/zenodo.14590730` (License: **CC-BY-4.0**, 9 archives, total **4,922.64 MB**)
  - HuggingFace: `phamquiluan/RCAEval` @ `8b6c06a7a15bcecdbf70b611a13b789c5925dc17` (License: **MIT**, **735** case folders + `cases.parquet`)
- **Verified Suite Breakdown & Sizes (Zenodo `14590730`):**
  - **RE1 (Metric-only, 375 cases: 125 OB + 125 SS + 125 TT; 3 resource + 2 network faults):**
    - `RE1-OB.zip`: **30.97 MB** (`md5:47cce26ed24140e8974e68f9db2a5e9c`)
    - `RE1-SS.zip`: **79.09 MB** (`md5:d2b15cbd3bb3cf6ec5f3cc65f7fac225`)
    - `RE1-TT.zip`: **279.66 MB** (`md5:48a26925ce47fd4bcfbedbae4f31475b`)
  - **RE2 (Multi-source: metrics + logs + traces, 270 cases: 90 OB + 90 SS + 90 TT):**
    - `RE2-SS.zip`: **245.63 MB** (`md5:bd747a8fc7c5be00c613e13fbf9dd74b`)
    - `RE2-OB.zip`: **1,191.03 MB** (`md5:b9e23f8842c404b396ffd2becff15de4`)
    - `RE2-TT.zip`: **2,801.35 MB** (`md5:a7fbcd1ada406067dcc50771ae398408`)
  - **RE3 (Multi-source + code-level faults, 90 cases: 30 OB + 30 SS + 30 TT):**
    - `RE3-OB.zip`: **190.84 MB** (`md5:96947589084348f9d12cba370313458e`)
    - `RE3-SS.zip`: **101.49 MB** (`md5:467964eddb2a4fef4d6486c4679e749b`)
    - `RE3-TT.zip`: **241.72 MB** (`md5:ae1eb5906fb4d13a16a6a5e58faaf30b`)
- **Critical Audit Findings from Source Inspection:**
  1. **Directory names leak ground truth:** `RCAEval/README.md` explicitly warns *"the raw case directories are named after their root cause"* (e.g., `re1ob_adservice_cpu_1`). Feature extractors MUST NEVER read directory/file names.
  2. **Existing time/delay flags in `RCAEval/main.py`:** `main.py` already has `--length` (window length) and `--tdelta` (fixed detection delay around anomaly timestamp). Our protocol must differentiate **causal event-time prefix replay** and **detector-triggered anchors + sequential stopping** from simple symmetric `--length` / `--tdelta` sweeps.
  3. **Subset plan for Step 3:** Download **`RE1-OB.zip` (31 MB)** and **`RE1-SS.zip` (79 MB)** (and `RE2-SS.zip` 246 MB for multi-source verification) first to verify exact column schemas (`time`, `inject_time`, log/trace timestamps, `arrival_time` presence/absence, sampling intervals) before committing larger storage.

### 1.2 AnoMod (`EvoTestOps/AnoMod`, arXiv:2601.22881, MSR 2026) — EXTERNAL VALIDATION CANDIDATE
- **Pinned References:** GitHub `EvoTestOps/AnoMod` @ `fdece0e54d9a0a0d286ed16f9fe52b493be88277` (MIT); Dataset relocated to Zenodo `10.5281/zenodo.18342898` (`AnoMod.zip`, **192.56 MB**, MD5 `30c5835190c3550c5efc34d6be4f9238`, **CC-BY-4.0**).
- **Assessment:** Very lightweight (193 MB), 5 modalities (logs, metrics, traces, API responses, code coverage) across SocialNetwork & TrainTicket. Deferred to post-pilot external validation after RCAEval schema/gate passes.

### 1.3 Fault Propagation-Aware Benchmark (FSE 2026, arXiv:2510.04711) — STRESS TEST CANDIDATE
- **Pinned References:**
  - Lightweight reviewer/smoke artifact: Zenodo `19494726` (`FSE_26_RCA_dataset_study_clean.tar.gz`, **2.30 MB**, Apache-2.0)
  - Full dataset archive: Zenodo `17105974` (`rcabench-absolute_anomaly.tar.gz`, **12,824.03 MB / 12.5 GB compressed**, CC-BY-4.0, plus `rcabench-fse-26.zip` 1.4 MB and `rcabench-platform-feat-fse26.zip` 0.56 MB).
- **Assessment:** Full dataset is too large (12.5 GB compressed) for immediate W1–W2 pilot on `D:` (28.8 GB free). Inspect lightweight `19494726` / metadata first if stress testing is needed after Week 4.

---

## 2. Contingency Benchmarks (Plans D & E — 20% W1–W2 Audit)

### 2.1 Plan D — Flaky Failure Logs (`AlshammariA/FailureLogClassifiers`, Zenodo `10531160`)
- **Pinned References:** GitHub `af0d4e2857922a5a3bb83b06fbb38d487d9fdaf8` (BSD-3-Clause); Zenodo `10531160` (24 `.tgz` files, **1,564.45 MB**, CC-BY-4.0).
- **Audit Findings:**
  - `processing-dataset/README.md` confirms flaky logs originate from `FlakeFlagger` while **all "True Failures" are PIT mutation runs (`<mutant>` XML blocks)**, not natural production regressions.
  - **Novelty alert verified:** Zenodo `23645351` (*"Wang, F. (2026). Replication materials for Failure-log ranking and selective dismissal across projects"*) returned `HTTP 410` (deleted `2026-11-15`), proving that cross-project selective dismissal on this dataset has already been studied in 2026.
  - **Contingency Risk:** **HIGH** (prior-art overlap + PIT-mutation-only oracle). Plan E appears stronger than Plan D as the independent fallback.

### 2.2 Plan E — Software Fault Localization (`rjust/defects4j` + `fault-localization-data`)
- **Pinned References:** `rjust/defects4j` @ `8c16da8230843cdc918eaf4ddb449637f02b83c6` (MIT, 854 active bugs + 10 deprecated across 17 Java projects); `bitbucket.org/rjust/fault-localization-data` (`HTTP 200`).
- **Audit Findings:** `fault-localization-data` provides `buggy-lines/` ground-truth mappings and links precomputed GZoltar coverage matrices (`matrix`, `spectra`, `tests`) hosted at `fault-localization.cs.washington.edu`, avoiding expensive Java re-execution on Windows. Step 3 light audit will verify live reachability of precomputed GZoltar spectra for 1–2 small projects (e.g., `Lang` or `Chart`).

---

## 3. Next Empirical Data Audit (Step 3)

1. Downloaded `RE1-OB.zip` (30.97 MB, MD5 `47cce26ed24140e8974e68f9db2a5e9c` ✓) and `RE1-SS.zip` (79.09 MB, MD5 `d2b15cbd3bb3cf6ec5f3cc65f7fac225` ✓) into `data/raw/rcaeval/` (`250` cases total, `0` failed).
2. **Observed raw schema & quirks:**
   - Directory layout is 3-level: `{suite}/{service}_{fault}/{run_id}/data.csv` + `inject_time.txt`.
   - `RE1-OB` includes a duplicate timestamp column `time.1` alongside `time`, plus `PassthroughCluster_*` and `main_*`; `time.1` is explicitly stripped by `src/data/rcaeval_adapter.py`.
   - `RE1-SS` includes cumulative counter columns (`*-total`, e.g., `node-disk-written-bytes-total`) which cause 100% early false alarms under naive expanding baselines; `detect_causal_alert_onset` handles this via rolling change-point detection excluding cumulative `-total` counters.
   - Neither `RE1-OB` nor `RE1-SS` contains `arrival_time`; replay claims are strictly bounded to *event-time causal replay* (`has_arrival_time=False`).
3. **Plan E light audit:** `http://fault-localization.cs.washington.edu/` (`HTTP 200`) and `bitbucket.org/rjust/fault-localization-data` (`HTTP 200`) confirmed reachable as backup; `RE2-SS.zip` (245.63 MB) queued for next multi-modality step.
