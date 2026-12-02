# Alpha.5 Step 8 — Advanced Swap Suggestions

Baseline: 1.0.0-alpha.5.7.1. Target: 1.0.0-alpha.5.8.

Retains existing bounded search (5 seconds, 1500 states, up to 6 units, first 12 valid candidates, top 5 displayed), preview, confirmation, undo/redo and new-version save. Ranks candidates by remaining issues, changed class-period rows, affected classes, affected teachers, teacher gaps, soft cost, class gaps and unit count. Counts merged and afternoon rows individually. Adds impact counts to option tabs.

Cycle operations now reject malformed steps, missing source, incomplete afternoon blocks and any newly reported validation issue (including double-period counts). Existing issues may remain; direct legacy move/remove behavior is unchanged. Double periods are validated, not moved as an atomic pair. Search completeness and global optimality are not guaranteed. No schema or solver weight changes. Flexible afternoon scheduling remains deferred.

Validation: 179 unittest tests passed (172 inherited + 7 new). OR-Tools and frontend dependencies unavailable in test environment; Mac integration and Windows CI required.
