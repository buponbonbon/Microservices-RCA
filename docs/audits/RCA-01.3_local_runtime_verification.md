# RCA-01.3 — Local Runtime Verification

**Date:** 2026-11-29  
**Repository:** `Microservices-RCA`  
**Synchronized Commit:** `4f9baf5fbe4d00d3ab71b3ff207dc6b89379461f`  
**Interpreter:** `Microservices-RCA\.venv\Scripts\python.exe` (Python `3.11.4`)  
**Dependencies:** `numpy==2.4.6`, `pandas==3.1.1`, `scipy==1.17.1`, `scikit-learn==1.9.1`, `psutil==7.2.2`, `pytest==9.2.0`

---

## 1. Executed Commands & Results

| Check | Command | Exit | Result |
|---|---|---:|---|
| Existing test suite | `.\.venv\Scripts\python.exe -m pytest -q` | `0` | **`7 passed in 20.97s`** (`test_no_leakage.py`: 4, `test_splits_and_metrics.py`: 3) |
| Artifact & R-06 check | `.\.venv\Scripts\python.exe scripts/audits/check_rca_01_3_artifacts.py` | `0` | `artifact_checks: PASS`; `r06_zero_score_defect_reproduced: true` (`svc_a_cpu -> svc`, `svc_a: 0.0`, `svc_b: 0.0`) |
| CLI smoke test | `.\.venv\Scripts\python.exe -m scripts.replay_cli --suite RE1-OB --case-index 0 --out-dir artifacts/audits/rca_01_3_local_smoke` | `0` | Wrote `online_boutique_5763527ffb4f_trace.json` and `.csv` |
| CLI OOB index | `.\.venv\Scripts\python.exe -m scripts.replay_cli --suite RE1-OB --case-index 9999 --out-dir artifacts/audits/rca_01_3_local_smoke_err` | `1` | `IndexError: case-index 9999 out of range (loaded 125)` |
| CLI negative index | `.\.venv\Scripts\python.exe -m scripts.replay_cli --suite RE1-OB --case-index -1 --out-dir artifacts/audits/rca_01_3_local_smoke_err` | `1` | `IndexError: list index out of range` (`max_cases = 0` → `bundles = []`) |
| CLI missing suite | `.\.venv\Scripts\python.exe -m scripts.replay_cli --suite NON_EXISTENT --case-index 0 --out-dir artifacts/audits/rca_01_3_local_smoke_err` | `1` | `FileNotFoundError: Suite directory not found: ...\NON_EXISTENT` |

---

## 2. CLI Smoke Trace Summary (`online_boutique_5763527ffb4f`)

- **Final Action:** `ABSTAIN` at `decision_horizon_sec = 300.0`
- **Calibrated Confidence:** `[0.2, 0.2, 0.2, 0.2, 0.2]` across `[10.0, 30.0, 60.0, 120.0, 300.0]` (unfitted `ConfidenceCalibrator` fallback prior `0.2` < `theta=0.60`, confirming `R-02`)
- **Top-5 Predicted:** `["cartservice", "recommendationservice", "productcatalogservice", "emailservice", "frontend"]` (ground truth for audit only: `adservice`)
- **Step Actions:** `WAIT` at `10s, 30s, 60s, 120s`; `ABSTAIN` at `300s`.

---

## 3. Closure Conclusion

- **RCA-01.3 is CLOSED as an audit** and **transferred to RCA-01.4** (and `RCA-02` through `RCA-06` for implementation remediation).
- **Unresolved Blockers:** All findings `F-01`–`F-07`, `D-01`–`D-02`, `A-01`–`A-02`, `L-01`, and `R-01`–`R-09` remain open in production code; W3–4 and W5–6 research gates remain **NOT PASS / HOLD**.
