# V1.0.0 – UI & Quality Regression (Step 5C)

No production code, schema, solver objective or version changes.

## Automated checks
Run in an isolated test environment:

```sh
cd backend
python -m unittest test_regression5c -v
python -m unittest discover -v
cd ../frontend
node --test *.test.mjs
npm run build
```

The three backend tests use a temporary SQLite database and actual HTTP routes with a seeded timetable (not a CP-SAT run). They check manual preview/save, preservation of original history, output cell position, dashboard/report agreement, and suppression of recommendations and deltas for incompatible scopes. Two JavaScript tests cover duplicate teacher names and multiple draft guards. They do not exercise the browser DOM.

## Manual acceptance on a copy of school data
- Search and group teachers; switch filters and projects; verify unsaved-change warnings.
- Edit plans and assignments; export and reimport; verify reset only on a disposable copy.
- Move lessons, preview swaps, undo/redo, save as a new version; check fixed lessons, activities, grouped afternoon lessons and C4/C5 restrictions.
- Inspect class/teacher/department timetables, print preview, five display rows, homeroom labels and borders. Verify VNEDU import separately.
- Compare dashboard and seven-sheet quality report; compare compatible and incompatible versions; check conflict reports.
- Run full backend with OR-Tools installed, frontend build and GitHub Actions before release validation.
