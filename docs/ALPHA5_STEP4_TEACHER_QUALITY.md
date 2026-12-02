# Alpha.5 Step 4 — Teacher quality baseline

Base: c392f83ca716ab7e588d063a2dec3ef435164793.
Adds `teacher_quality` to GET /api/solver/quality/{rid}, preserving existing fields. Counts unique occupied periods per teacher/session, including merged classes without double counting. Reports daily load, longest consecutive run, maximum session load, gaps, dual-session days, and advanced-rule penalties/violation units from the existing assessor. Includes teachers with assignments in scope even if no lessons were placed. Gap rate range is descriptive, not a fairness objective; inactive teachers are excluded. Partial class or session scopes are flagged. Gaps count numeric missing periods between lessons, as in existing assessor. Advanced penalties exclude positional and reserve rules and are not the complete solver objective. Results reflect current configuration, not necessarily historical configuration. No schema, UI, solver objective, or weights changed. No CP-SAT validation in this environment (OR-Tools absent).

Validation: 140 unittest tests passed (7 new). Test real CP-SAT and compare identical scopes/configurations on target machine before changing objective weights.
