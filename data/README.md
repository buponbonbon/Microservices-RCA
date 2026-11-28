# Data Directory Policy & Download Instructions

**CRITICAL RULE:** Never commit raw datasets, telemetry archives, or large Parquet/CSV files into Git. Keep all raw downloads inside `data/raw/` (ignored by `.gitignore`).

## Pinned Dataset Sources (Verified 2026-11-28)

### 1. Primary Benchmark — RCAEval (`Zenodo 14590730` / `HF phamquiluan/RCAEval`)
- **DOI:** `10.5281/zenodo.14590730` (CC-BY-4.0) · Code: `phamquiluan/RCAEval` @ `3c3e25f3f5` (MIT)
- **Pilot Subset (356 MB total compressed):**
  - `RE1-OB.zip` (30.97 MB, MD5 `47cce26ed24140e8974e68f9db2a5e9c`)
  - `RE1-SS.zip` (79.09 MB, MD5 `d2b15cbd3bb3cf6ec5f3cc65f7fac225`)
  - `RE2-SS.zip` (245.63 MB, MD5 `bd747a8fc7c5be00c613e13fbf9dd74b`)
- **Download & Verify:** Use `scripts/download_rcaeval_sample.py` (verifies exact MD5 checksums against Zenodo `14590730` and extracts into `data/raw/rcaeval/`).

### 2. Optional External Validation — AnoMod (`Zenodo 18342898`)
- **DOI:** `10.5281/zenodo.18342898` (CC-BY-4.0) · `AnoMod.zip` (192.56 MB, MD5 `30c5835190c3550c5efc34d6be4f9238`).
- Download deferred until post-pilot external validation if compatible.

### 3. Stress Test (Deferred) — FSE 2026 Fault Propagation-Aware Benchmark (`Zenodo 17105974` / `19494726`)
- Full dataset `rcabench-absolute_anomaly.tar.gz` is 12.5 GB compressed; lightweight metadata/smoke artifact `19494726` is 2.30 MB. Deferred due to local storage budget (~28.8 GB free on `D:`).

## Local Layout

```text
data/
  README.md          # Tracked instructions
  raw/               # Gitignored raw downloads & extracted cases
    rcaeval/
```
