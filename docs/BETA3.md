# Beta.3 – Cross-platform regression baseline

Version 1.0.0-beta.3. No schema, solver, or application data changes.
Existing Windows packaging and smoke checks remain in place. Additional CI jobs
run backend tests, JS unit tests and frontend build on macOS 14 and Ubuntu 24.04.
Four disposable SQLite tests cover Unicode paths, independent process ownership,
interrupted transactions and independent backup copies. Abrupt process exit is
not a physical power-loss test. The test opens SQLite writable to recover any
rollback journal before checking launcher ownership; automatic recovery of a hot
journal by the launcher itself is not verified. Never test crashes on live data.

Local Linux: 218 backend tests and 10 JS tests passed. React dependencies and
OR-Tools unavailable locally; CI and real machine acceptance remain required.
Check real solver, export consistency, startup/stop, backup/restore on a copy,
Windows installer, and macOS launcher before RC. Remaining UI refinements are
not included in this patch.
