# Alpha.5 Step 9 – Performance baseline improvements

Equivalent candidate filtering by session, precomputed plan counts and unit targets. No change to objective, constraints, afternoon blocks, or database schema. Search telemetry reports first solution time (CP-SAT wall time), callback count, current objective and bound. Old results remain compatible.

Cancellation remains unchanged: stopping a job discards its unpublished result. Keeping the best solution on user stop requires a separate explicit stop mode, distinct from shutdown cancellation.

Benchmark on the same database snapshot, scope, hint, workers and time limit. Compare model time, candidate positions, first solution time, objective and validation. Repeat runs; parallel CP-SAT is not deterministic. No speedup is claimed without measurement.
