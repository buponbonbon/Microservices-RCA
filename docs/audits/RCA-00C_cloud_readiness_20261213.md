# RCA-00C — Cloud execution readiness (2026-12-13)

Base: d022ae550f8d9539260e48ece53c5c61d1729ef6 (RCA-01.4).
Status: IMPLEMENTED / EXECUTION UNVERIFIED until a completed run is inspected. No scientific gate changes.

## Scope and acceptance
- Fresh Ubuntu CPU checkout, Python 3.11, dependency installation and pip check; record resolved dependencies, commit, platform, available memory and disk.
- Run existing pytest suite; preserve JUnit and log even if failures occur. Passing historical tests does not resolve RCA-02–06.
- Download only the two pinned RE1 archives from Zenodo 14590730, verify published MD5, record SHA256, bound download and extraction. No raw telemetry or archive uploaded or committed.
- Load one case per suite as a bounded infrastructure smoke, not a corrected pilot or dataset integrity audit. Measure command-level wall time and peak RSS using GNU time.
- Upload only small readiness evidence for 14 days; inspect actual run and artifact before declaring cloud technical readiness. Preserve run URL, SHA, outcomes, resources and dependency versions in a small tracked closure report.
- No RE2/RE3, no old pilot rerun, no new model, no changes to historical results, splits or research claims. W3–4 and W5–6 remain HOLD.

## Proposed execution migration
After passing infrastructure check and confirming no irreplaceable local-only evidence, replace the local-execution implementation requirement in the RCA-01.4 backlog with independent fresh hosted-runner execution, retaining every existing acceptance criterion, real-data check and scientific gate. Hosted runner tests should exercise the committed code rather than trusting agent statements. Dependency snapshots alone are not a full environment lock; lock and repeatability belong to RCA-06. If hosted resources fail, record actual failure and use the smallest necessary local fallback.

## Local-only handoff (read-only audit)
Fetch origin, compare local HEAD to origin/main, report working tree / untracked files / unpushed commits. Inspect ignored files by category, report only counts, paths of non-sensitive scientific artifacts and whether reproducible; never upload secrets, raw data or environment files. Check whether any unique research evidence is absent from GitHub, and preserve it locally. No implementation duplication or destructive cleanup.

## Next
RCA-02 and RCA-05 after cloud readiness check; RCA-03 depends on RCA-02, RCA-04 on RCA-05, RCA-06 integrates all, then RCA-07 only after its existing gate. Author approval and untouched confirmatory data remain required for scientific decisions.
