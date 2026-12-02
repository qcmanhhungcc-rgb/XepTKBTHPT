# hTKB Alpha.5 Final — release candidate for Beta validation

Baseline: 1.0.0-alpha.5.10, archive commit 75175a6df079e68193f96f4f708e2521ec81d703.

Scope: freeze features, synchronize version, add real HTTP/SQLite integration tests for timetable comparison. No solver, schema, scoring, branding or service identity changes.

Five integration tests cover valid versus incomplete results, ties, scope mismatch, cross-project isolation, invalid selection and preservation of stored history. Fixtures are synthetic and isolated. No production database is required.

Release gates (manual/CI): full backend suite; frontend build; Windows portable and installer workflow; macOS launcher and correct database; backup/restore on a copy; Excel import/export and VNEDU; real CP-SAT morning/afternoon/both; partial rescheduling preservation; keep/cancel; manual swap and locks; comparison; reopen saved history. Record benchmark under identical input and settings before claiming speed improvements.

Limitations: comparison uses current configuration, not historical constraints; objective score differs from CP-SAT objective. Integration tests do not run CP-SAT. Do not promote to Beta until platform and real-data checks pass. Preserve stable fallback versions and develop-flexible.
