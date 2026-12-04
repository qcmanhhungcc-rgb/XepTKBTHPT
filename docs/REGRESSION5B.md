# Step 5B — Solver & Constraint Regression

Run from backend with the project virtual environment and TKB_DB_PATH unset:

    python -c 'import ortools; print(ortools.__version__)'
    python -m unittest test_regression5b -v
    python -m unittest discover -v

Three integration scenarios use the existing isolated API fixture and real
execute_snapshot, without mocking solve: fixed/forbidden slots and partial
rescheduling; afternoon block and class activity; reset and reassignment.
Each successful solve must publish a new run; rejected incomplete assignments
must not publish. Assertions compare semantic rows rather than solver unit IDs.
The three tests are skipped without OR-Tools; a skipped run is not acceptance.
No production database or production solver changes are required.

Remaining manual acceptance: merged afternoon groups, room conflicts, double
periods, soft teacher objectives, cancellation/keep-best, conflict core and
60/120/300-second runs on an independent copy of the school database.
