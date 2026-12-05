# Step 5 Final – Release Validation

## Release gate
Run from repository root in the development virtual environment, with no production database configured:

```sh
unset TKB_DB_PATH
python scripts/release_gate.py backend
python scripts/release_gate.py frontend
cd frontend
npm ci
npm run build
```

Backend must execute at least 283 tests with zero failures, errors or skips. Frontend runs all top-level *.test.mjs suites (16 tests at Step 5C). CI uses these same commands on Windows, macOS Intel and Ubuntu. Do not bypass missing OR-Tools.

## Manual acceptance on the exact candidate commit
- Verify all three CI jobs succeed; download artifacts from that run only.
- Verify SHA-256 sidecars; inspect packages for school databases, backups and credentials.
- Windows x64: fresh install, launch, solve a small fixture, export Excel/vnEdu, stop; upgrade a copy of RC.2 data, check counts and integrity; uninstall without deleting data. Test portable separately.
- macOS Intel: mount DMG, copy app, launch, solve and export; replace app with a copy of existing data, check counts and integrity, stop and remove app without deleting data.
- Restore a backup on isolated test data. Verify saved timetable history, fixed lessons, groups and activities. Never use the production database for destructive tests.
- Record OS, architecture, commit, workflow run, artifact hash, test results and unresolved issues. Existing CI reinstall/replacement smoke tests do not prove upgrade from every older release.
- Apple Silicon native and signing/notarization are not validated. Do not claim support or signatures without evidence.

## Publish only after acceptance
Keep backup branches/tags and develop-flexible. Check that v1.0.0 does not already exist locally or remotely; never force-move a published tag. Tag the exact accepted commit, push tag, create a draft GitHub Release, attach the three packages and their SHA-256 sidecars, INSTALL_1.0.0.md and RELEASE_1.0.0.md. Verify downloads before publishing. No automatic publication from CI.
