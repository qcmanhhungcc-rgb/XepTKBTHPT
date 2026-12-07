# V1.1 Alpha.1 Architecture Final

Design checkpoint, not a production Flexible solver. V1.0.0 remains unchanged.

## Contracts
- Timeframe: stable slot IDs, adjacency within day/session, matching activity.
- Teaching units: actual periods, explicit block length, shared class membership; legacy afternoon blocks remain C1–C3.
- Compatibility: read-only schema-1 snapshot; effective assignments; no migration or history rewrite.
- Solver prototype: exact block counts and exclusive class/teacher/room resources. Restrictions and occupied slots are supplied by caller, not automatically loaded from the database.
- Regression: synthetic scenarios plus SQLite-to-preview-to-candidates-to-CP-SAT contract. Release gate requires six Flexible suites, at least 356 backend tests, no skips/failures.

## Remaining implementation gates (proposed Alpha.2 sequence)
1. Versioned schema and transactional migration with verified backup/rollback; explicit units and activity policy. Preserve IDs and historical records; flag incompatible history without deleting it.
2. API/UI for flexible timeframe and plans, assignments and shared groups; validate teacher/subject/room/class references and mixed block lengths.
3. Production solver adapter: load restrictions and activities, fixed/locked lessons, advanced hard constraints, partial rescheduling, cancellation and diagnostics. Keep legacy solver selectable until parity.
4. Independent result validation, soft objectives and quality reporting; manual edits, exports and VNEDU compatibility.
5. Regression on isolated real database copies, controlled performance comparisons and packaging. No production migration until acceptance.

The prototype does not prove feasibility under all production constraints. Historical assignment warnings remain warnings; no automatic repair. No performance improvement is asserted. No schema, API, UI or production solver changes in this checkpoint.
