# Step 4D – experimental objective engine

Read-only CLI: `python backend/flexible_objective11.py DATABASE PROJECT --seconds 30 --policy legacy`.
The engine compiles hard constraints before adding weighted soft terms. It retains signed coefficients from the audit, excludes inactive and zero-weight terms, counts shared subject placements once for position rules, and follows legacy reserve deficit semantics. The model validator rejects invalid objectives including overflow. Selected placements are independently checked; no production solver or database write path is enabled. Flexible policy remains subject to existing compatibility checks. Cancellation is available through the experimental Python API; the CLI has a bounded solve time. A failed certification is not a usable schedule.

## Acceptance scope
The Python `run` function accepts an optional cancellation Event. The watcher requests CP-SAT stop; pre-cancellation returns UNKNOWN. The CLI exposes a search budget (0 < seconds <= 120), not a whole-process deadline. A feasible result is returned only after hard certification and per-term independent scoring agree with the solver objective. `persisted` and `solver_ready` remain false. The CLI does not expose an interactive cancellation control. Runtime cancellation, aggregate overflow and real-school benchmarking require separate acceptance evidence.

## Step 4E.1 runtime safety
The objective uses a conservative absolute domain bound of 2^53-1 to permit exact integer comparison with the solver double result. This can reject models whose actual attainable objective is smaller. Cancellation is reported for UNKNOWN/FEASIBLE when the watcher issued a stop request; a proven OPTIMAL or INFEASIBLE result takes precedence. UNKNOWN alone does not prove timeout. Watcher delivery is tested with a controlled solver double; native mid-search cancellation and real-school benchmarking still require acceptance evidence.
