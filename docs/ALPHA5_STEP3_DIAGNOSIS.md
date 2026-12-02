# Alpha.5 Step 3 – Solver diagnosis

Baseline: 900a43c51240c33c2d655efbac9b1c0f2ebf5a7d.

Adds read-only status explanations and preflight guidance to asynchronous jobs and the Solver UI. Existing HTTP 422 text is preserved. No changes to constraints, objective, schema or publication policy. UNKNOWN is not proof of infeasibility; INFEASIBLE is proof for the current model only. Suggested checks are not proven causes. Existing matching, fixed lesson and afternoon checks remain unchanged. No assumption literals or unsat core extraction in this patch. Direct HTTP preflight errors retain their original text.

Run `python -m unittest discover -v` in backend; build frontend with `npm ci && npm run build`. Test actual feasible, infeasible, unknown and cancelled runs on a copy of school data. Verify no failed run is saved.
