# MM status — 2026-12-15
- Scope: mandatory multimodal RCA; Q1/APC=0. MM-00 complete.
- MM-01 remains FAIL / repair verification pending. First run 49313000297 artifact 16772533140; second run [49338360828](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49338360828) artifact 16782328461 (13062 bytes, SHA256 f4aef6410de9567b0573a031f982a25f0929897f591e91515defc28a854d86e5; downloaded, hash and CRC verified).
- Second run at ac7311880932dc0ec5d6bc68a3f55b3ecd9af7fb: 2/6 passed (SS metrics/logs); 4/6 failed (OB/TT trace timestamp epoch incompatible with index anchor). Metrics/logs successfully read for all six. No training; zero heldout telemetry downloaded per artifact.
- Repair commit 639b4a401cc4545408f64b62622de8370d802e8a: explicitly convert datetime resolution to seconds, compare trace clock to observed metric clock rather than assuming index anchor units, record Arrow dtype and numeric range and require unique scaling. This is a diagnostic repair, not validated alignment. Push-triggered workflow configured; new run not yet visible at last check.
- Next: inspect Actions for repair commit, verify artifact, then check exact time overlap, anchor units and service mapping before MM-02. If clock still fails, inspect recorded diagnostics and source schema, do not guess offset. MM-02–05 pending. No main changes or paid resources.

## Third run — 2026-12-15
- Run 49363545235 failed, artifact 16794299908, 13303 bytes, SHA256 a97105aa191a50bbf0d7da4220e763752c84f6ce1b2920c731b70ce564155ecf verified with ZIP CRC. 2/6 PASS, 4/4 trace clocks incompatible; zero heldout telemetry downloaded per summary.
- Trace time Arrow large_string, parsed min=max per batch around epoch 1797231420–1797280500 (Dec 2026), whereas metrics are Jan 2024. Suspect implicit date insertion on time-only strings, not proven without raw clock samples. Do not infer an offset or claim alignment.
- Commit bc847f99ef25020d107869bad1ec0f9d9b097b8b rejects implicit date parsing and adds bounded clock samples, schema and explicit span-start alternatives diagnostics. Next: inspect push-triggered run; establish source timestamp semantics before any alignment or MM-02. No new model metrics.

## Fourth run — 2026-12-15
- Run 49388099128 failed; artifact 16805229988, 13568 bytes, SHA256 fa1cab1e4d69a6adc87b6d1a184b4c186d401d96162545fdae39086c7eee00ce independently verified with ZIP CRC. 2/6 PASS; zero heldout telemetry downloaded per summary.
- Confirmed raw trace time is HH:MM in all four sampled cases. Explicit startTime integer clock uniquely scales by 1e6 into observed metrics interval in all four batches. startTimeMillis exists in schema but values not yet verified. No arbitrary offset.
- Repair 3aba3c13195421f914aa6b9f4405f28b02775850 selects startTime microseconds, requires startTimeMillis agreement within 1.01 ms and all sampled spans inside metric interval. Strict check may expose legitimate boundary differences; inspect rather than silently relax. This is unvalidated code, not PASS. Next inspect push-triggered run, then service mapping and full-window coverage before MM-02. No training or SOTA scores.
