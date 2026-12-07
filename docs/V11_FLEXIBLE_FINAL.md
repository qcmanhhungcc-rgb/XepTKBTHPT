# Alpha.2 Final — coordinated draft engine

Run `python backend/flexible_validation11.py V2.sqlite3` first, then
`python backend/flexible_final11.py V2.sqlite3 1 [--draft draft.json]`.
The latter reads one validated repository snapshot. Draft JSON keys are
`plan_edits`, `assignment_edits`, `groups`; omitted groups preserve existing
shared allocations, an empty list removes all sharing in the draft.
Existing IDs only. Plan edits support actual_periods, block_length, activity,
session; assignment edits support actual_periods and block_length. Group
members must have compatible class/teacher/subject/room and placement policy.
No database writes, schema change, API or production solver integration.
READY means per-plan conservation, matching block lengths and per-unit
structural capacity, not global feasibility. Invalid inputs raise errors.
Legacy C123 is retained for existing legacy assignments with unchanged activity,
afternoon session and length three. Synthetic both-session tests are not a
production school solve. Recovery remains the verified copy-only V1 procedure.
