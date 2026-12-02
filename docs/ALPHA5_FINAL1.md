# Alpha.5 Final.1
- Class activity bulk copy/delete, scoped to project and explicit class IDs; atomic transaction, skip or overwrite collisions, fixed lesson conflict rejects batch.
- Timetable and class Excel exports include current activities within saved scope. No activities inserted into VNEDU or teacher exports (no teacher assignment for activities).
- Historical results use current activity configuration; existing saved lessons are not rewritten. Re-evaluate and reschedule after activity changes.
- No schema migration. Browser, desktop packaging and live solver acceptance required.
