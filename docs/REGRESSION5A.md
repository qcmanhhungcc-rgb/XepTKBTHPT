# V1.0.0 – Step 5A: Data & System Regression

No production code or schema changes. Run with `TKB_DB_PATH` unset in a separate terminal:

```sh
cd backend
python -m unittest test_regression5a -v
python -m unittest discover -v
```

The new tests use temporary SQLite files and real HTTP endpoints. They cover backup/restore with audit and saved history, matrix updates followed by rejected batch rollback, and rejected corrupt backup restore. All three verify SQLite integrity and foreign keys. Restore audit logs may legitimately change after a rejected restore.

Existing suites cover migrations, backup failure, bulk import rollback, assignment matrix and API operations. These are not substitutes for acceptance on a separate copy of real school data. Never test destructive restore against the production database. OR-Tools-dependent skipped tests must run before release. Windows/macOS packaging and browser acceptance remain separate gates.
