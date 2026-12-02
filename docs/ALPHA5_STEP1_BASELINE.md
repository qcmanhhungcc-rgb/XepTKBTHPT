# Alpha.5 Step 1 — Solver performance baseline

Base: d84f1d683a8a08ef5d3be3bd95f8f663218b9c92.
No changes to constraints, objective, schema, or cancellation/publish logic.
VERSION remains 1.0.0-alpha.4 during this instrumentation step; version promotion is deferred.

## Metrics (seconds, monotonic clock)
- snapshot_seconds: connection opening and snapshot creation/check.
- preflight_seconds: source loading and preflight validation.
- model_seconds: model creation through solver configuration.
- search_elapsed_seconds: elapsed Solve call including callback overhead.
- result_validation_seconds: extraction, count checks, result guard and reserve assessment, for feasible results only.
- Existing build_seconds includes preflight and setup; do not add it to the new component metrics.
- Existing seconds is CP-SAT WallTime. Publication/commit time is not measured.
- Early cancellation or exceptions may have no metrics.

## Benchmark protocol
Use a copy of the same school database, same project and constraints, same machine and OR-Tools version. Run three repetitions each with 1, 4 and (if supported) 8 workers, same time limit, no hints. Record status, objective, bound, variables, constraints, all timing metrics and row count. Compare medians only among comparable runs; verify result validity and feasibility separately. Do not compare objectives across different optimization profiles. Keep the source database unchanged except for run history; use a fresh copy for each repetition if needed.

## Audit findings / deferred work
- Plan validation repeatedly scans assignments for each plan; candidate for indexing by plan ID.
- Candidate positions are expanded per period even for shared afternoon variables; preserve period accounting when optimizing.
- The local name buckets is reused in the daily/session limit section; review before restructuring.
- Snapshot copy and publication are separate from CP-SAT search; keep stale-result and cancellation protections.
- Direct Uvicorn/SQLite access and legacy log rotation remain Alpha.4 limitations.

## Verification
117 unittest tests passed on Linux (5.866 s), including two new snapshot metric tests using mocked solve. OR-Tools unavailable here: real model timing, full-school benchmarks, macOS/Windows execution and CI remain unverified. No performance improvement is claimed.
