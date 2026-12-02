# Alpha.5 Step 2 — Constraint architecture

Baseline: f486451a5ae410ca1b670c51fd2d5cc050fb5ce5.

- Shared position vocabulary for schema, matrix and solver preferences.
- Shared validation for teacher, class and subject limit configurations; existing ranges and weights preserved.
- Readiness reports duplicate position rules, contradictory soft preferences and blocked soft preferences as warnings. Blocked plus mandatory teaching is an error. Full-class solver runs also check that conflict within the selected session slots.
- No automatic deletion, deduplication, weight change, database migration or relaxation of hard constraints.
- Existing partial scheduling semantics remain unchanged. Reserve rules, fixed lessons, double periods and cross-resource feasibility are not redesigned.
- Linux regression: 117 baseline tests; 126 after patch. OR-Tools unavailable locally; real CP-SAT and Windows packaging require CI and actual data testing.
