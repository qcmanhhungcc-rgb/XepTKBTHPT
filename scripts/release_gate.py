"""Run every release regression; fail on skipped tests or missing suites."""
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


def backend():
    if os.environ.get('TKB_DB_PATH'):
        raise SystemExit('Unset TKB_DB_PATH before release tests')
    os.chdir(ROOT / 'backend')
    sys.path.insert(0, str(Path.cwd()))
    required = ('test_timeframe_engine11.py', 'test_teaching_unit_engine11.py',
                'test_database_compat11.py', 'test_solver_integration11.py',
                'test_flexible_regression11.py', 'test_architecture_final11.py',
                'test_database_schema_v2.py', 'test_flexible_repository11.py',
                'test_flexible_timeframe11.py', 'test_flexible_plan11.py', 'test_flexible_assignment11.py', 'test_flexible_groups11.py', 'test_flexible_validation11.py', 'test_flexible_final11.py', 'test_flexible_solver_adapter11.py', 'test_flexible_candidates11.py', 'test_flexible_hard_constraints11.py', 'test_flexible_hard_integration11.py', 'test_flexible_advanced_hard11.py', 'test_flexible_advanced_diagnostics11.py', 'test_flexible_teacher_conflict11.py', 'test_flexible_preflight11.py', 'test_flexible_resolution11.py', 'test_flexible_hard_audit11.py', 'test_flexible_basic_limits11.py', 'test_flexible_class_subject11.py', 'test_flexible_reserve_pairs11.py', 'test_flexible_certification11.py', 'test_flexible_soft_audit11.py', 'test_flexible_teacher_soft11.py', 'test_flexible_class_subject_soft11.py', 'test_flexible_objective11.py', 'test_flexible_objective_control11.py', 'test_flexible_objective_verify11.py', 'test_flexible_objective_acceptance11.py', 'test_flexible_objective_runtime11.py')
    if any(not Path(name).is_file() for name in required):
        raise SystemExit('Missing Flexible regression suite')
    suite = unittest.defaultTestLoader.discover('.')
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    ok = result.wasSuccessful() and result.testsRun >= 569 and not result.skipped
    if not ok:
        print('Release blocked: failed, skipped or missing backend tests', file=sys.stderr)
    return ok


def frontend():
    files = sorted((ROOT / 'frontend').glob('*.test.mjs'))
    if len(files) < 4:
        raise SystemExit('Missing frontend regression suites')
    return subprocess.call(['node', '--test', *map(str, files)], cwd=ROOT / 'frontend') == 0


if __name__ == '__main__':
    if len(sys.argv) != 2 or sys.argv[1] not in ('backend', 'frontend'):
        raise SystemExit('Usage: release_gate.py backend|frontend')
    raise SystemExit(0 if globals()[sys.argv[1]]() else 1)
