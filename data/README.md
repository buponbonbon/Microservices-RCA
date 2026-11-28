# Data Directory Policy & Download Instructions

**CRITICAL RULE:** Never commit raw datasets, telemetry archives, or large Parquet/CSV files into Git. Keep all raw downloads inside `data/raw/` (ignored by `.gitignore`).

## Expected Local Layout

```text
data/
  README.md          # This file (tracked)
  raw/               # Raw downloaded datasets (gitignored)
    rcaeval/
    anomod/
    fse2026/
    plan_d_flaky/
    plan_e_fl/
  processed/         # Small derived sample manifests/subsets only if gitignored or explicitly tiny
```

## Download & Checksum Verification Workflow

Download instructions, pinned commits/DOIs, license checks, and SHA-256 verification commands will be documented here as each benchmark is audited in Step 2 and Step 3.
