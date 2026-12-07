# V1.1 Alpha.1 Step 6 — Regression Test Design

Synthetic structural scenarios exercise Timeframe, TeachingUnit and the Step 5 compiler. The existing compatibility tests separately exercise SQLite preview. No production database or solver entrypoint is changed.

Run from backend: `python -m unittest test_flexible_regression11 -v`.
Run the existing release gate from repository root with TKB_DB_PATH unset. OR-Tools is required for acceptance; skipped tests are not a pass.

Coverage: both sessions, lengths 1–5, gaps and activity restrictions, day boundaries, legacy C1–C3, shared resource deduplication, resource bans, deterministic read-only compilation, exact block counts and infeasibility.

Future integration gates: actual legacy SQLite preview through compiler with current restrictions; fixed lessons and locks; advanced hard/soft rules; partial rescheduling; quality and exports; migration rollback and historical versions; full-school runtime and platform checks. Flexible synthetic reports use the prototype legacy-preview-v1 envelope, not a new persisted schema. Both-session reports are synthetic and are not produced by legacy conversion. No equivalence to production Solver is claimed.
