# Alpha.5 Step 5 — Class timetable quality metrics

Base: 0ee3ca3c9a4dfd184eb57ac0471cba3205e9419c.

The existing quality endpoint now includes `class_quality`, without changing legacy `classes` or `criteria`. It describes unique occupied positions, teaching positions, fixed activity positions, overlap, gaps, workload, consecutive periods, subject distribution and advanced class penalties. Activities are restricted to classes represented by scoped plans or valid result rows, and to the requested session. Subject distribution counts unique teaching positions per subject. The report includes empty planned classes and marks partial results. Gap rates are descriptive, not fairness optimization.

No solver objective, database schema, frontend or version changes. Existing validation remains authoritative. The new penalty totals cover advanced class rules only, not all hard or soft constraints. Activities-only classes without scoped plans or result rows are not included. Metrics use current configuration and numeric period gaps, consistent with existing advanced quality assessment.

Validation: 148 unittest cases passed (8 new). OR-Tools unavailable in the test environment; actual CP-SAT and desktop runtime require local verification.
