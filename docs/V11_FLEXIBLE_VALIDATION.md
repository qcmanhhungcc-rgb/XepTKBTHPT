# Alpha.2 Step 7 — Data Validation & Compatibility

Offline CLI: `python backend/flexible_validation11.py DATABASE_V2`.
Exit 0 means the retained legacy projection matches and individual teaching units have structural capacity; exit 1 means validation failed. Historical audit warnings are not fatal. A single SQLite in-memory backup is used; no source writes. The legacy schema marker is restored only in memory for the legacy audit.

This is a migration-baseline validator, not a validator for arbitrary future persisted flexible edits. It compares plan and assignment quantities/block lengths by ID and teaching units as a multiset (including members and C123 policy). It checks all terms, repository integrity and conservation, and individual block capacity. It does not prove global scheduling feasibility, compare an external V1 file (use repository verify), validate draft edits, or replace the production solver. Stop the app before operational validation. Do not open V2 in V1.
