# Replay MM09–10 without a new campaign read

Run at the repository root of research/mm-08-telemetry. Inputs are derived summaries and hashes. No raw messages, held-out test telemetry or archive downloads. The mm09-10-evidence Actions artifact supplies run receipts, derived ZIPs, measurements and final model bytes. Extract it into a separate directory, set D to its absolute path, and use a fresh environment. Treat binary models as untrusted unless their SHA256 matches the committed lock. The offline check never unpickles them. The archive contains the original validation ledgers and the development replay after scratch disconnection. Elapsed times in that replay need not equal those from development. The original timings are retained in MM09_SCORES.json.

```bash
export D=/absolute/path/to/extracted/checkpoint
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
python -m pip install numpy==2.3.5 scipy==1.17.0 pandas==2.2.3 scikit-learn==1.8.0
python -m unittest discover -s tests -p 'test_mm09*.py'
python -m unittest discover -s tests -p 'test_mm10.py'
python -m unittest discover -s tests -p 'test_mm_08.py'
python -m scripts.audits.mm10_replay_check "$D" "$D/results"
python -m scripts.audits.mm09_verify "$D"
python -m scripts.audits.mm09_diagnostics "$D"
```

Primary environment CPython 3.12.16 x86-64. Hashes of serialized fitted models may depend on package builds. New timing values need not equal retained values. The following commands reproduce training, never select against validation. Keep published output intact.

```bash
mkdir -p new-results
python -m scripts.audits.mm09_model "$D" new-results 1
python -m scripts.audits.mm09_model "$D" new-results 2
python -m scripts.audits.mm10_lock "$D" new-results
cp "$D/results/ease.json" "$D/results/official.json" new-results/
python -m scripts.audits.mm09_stats "$D" new-results
python -m scripts.audits.mm09_runtime "$D" new-results
```

EASE-RCA uses the author's source directly, with these import paths. Primary evaluation ran only the two pinned Python source files with the same Git blob IDs as the following checkout. The original paper cadence differs.

```bash
git clone https://github.com/ss2lyf/EASE-RCA.git ease-upstream
git -C ease-upstream checkout de07ed3a1bea226937088b8041aa6c7af5730c94
mkdir -p ease-src/RCAEval/io
cp ease-upstream/RCAEval/RCAEval/io/time_series.py ease-src/RCAEval/io/
cp ease-upstream/RCAEval/RCAEval/e2e/ease.py ease-src/
PYTHONPATH="$PWD/ease-src:$PWD" python -m scripts.audits.mm09_compare "$D" ease new-results/ease.json
```

Exact locked scoring commands for audit only. No fitting or changes based on their outputs. RCAEval methods require the separate Python 3.8 environment, author lock and patched causal-learn files in mm09-official.yml and mm10-official.yml. Use the retained official ledgers for offline replay. While Actions artifacts are live the equivalent receipt fetch is `python -m scripts.audits.mm09_fetch "$D" validation`. This fetch does not replace the replay archive's initial checkpoints or trained model files.

```bash
python -m scripts.audits.mm10_score "$D" new-results local
PYTHONPATH="$PWD/ease-src:$PWD" python -m scripts.audits.mm10_score "$D" new-results ease
cp "$D/results/val-official.json" new-results/
python -m scripts.audits.mm10_report "$D" new-results
```

## Lineage and interpretation

MM09AR_FREEZE, MM09B_FREEZE and MM10_VALIDATION_FREEZE define access, resource and decision rules. Code under scripts/audits uses module invocation. Each training ledger row is [injection, regime, method, worst-tied rank, zero-based predicted service index, individual seed ranks]. Fit rows are [last training index, method, seed, serialized bytes, SHA256, elapsed seconds]. Names and targets only support scoring. Censored streams have explicit availability fields. No post-hoc reruns to optimize a negative validation outcome.

A7 and initial clock audit remain unchanged. Validation uses the same CC BY 4.0 data release by José Pedro Santos Mendes, [Zenodo 22942816](https://doi.org/10.5281/zenodo.22942816). Derived summaries aggregate to five-second service bins, retaining only counts, metric means, duration means, error proxies and directed edge counts. Per-file hashes, folder paths and timing diagnostics support audit and are never predictors. See MM10_OVERLAP for attribution and the limits of interpretation.
