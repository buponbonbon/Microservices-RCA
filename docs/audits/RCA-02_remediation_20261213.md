# RCA-02 — Decision semantics, metrics and comparators
Status: IMPLEMENTED / TESTS PENDING. Scientific gates HOLD.
Base: 9100749fdab630eb7e08314aa4ce36f30ea3bafc.
RCA-05 independent run 49067261635 succeeded: 11 targeted and 18 full tests, 250 incidents, four matching ID/split manifests. Artifact 16656039440, SHA256 fdd57dee692d683e0d720fb4aeedde0a841185e365770cbc4b54298d8a8be15c.
F-01/F-04: only STOP carries committed ranking. ABSTAIN/NO_ALERT remain in denominator with zero unconditional success; selective accuracy/risk null at zero coverage. Diagnostic ranking retained in trace.
F-03: fixed ranking, fixed selective, confidence-only and sequential comparators. Fixed declines zero evidence and top ties. Use same information and development-selected thresholds, report realized coverage/risk and paired unconditional success, no test tuning. RCA-03 owns confidence fitting.
F-07: invalid grids/parameters/scores/confidence rejected; deterministic diagnostic tie order, no STOP on ties. Zero confidence on no evidence is sentinel.
F-06: offline precomputed accounting; separate alert-relative horizon and no-alert deadline; cumulative prefix rows and visited ranking compute only. Actual online wall time and unique row visits unknown, RCA-06 pending.
Legacy pilot and CLI not approved for execution; runner integration under RCA-03/04/06. Historical artifacts unchanged. F-05 remains unresolved. RCA-07 exploratory only.
Cloud tests capture commit, dependencies, JUnit, logs and JSON. Local inventory report not yet available; full migration closure and main integration pending. No RE2/RE3, no new human tasks.
