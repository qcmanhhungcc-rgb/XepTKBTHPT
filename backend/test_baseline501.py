import json
import unittest
from unittest.mock import patch
import test_solver407
from solver60 import execute_snapshot

# Reuse the existing isolated SQLite fixture without duplicating its tests.
class BaselineTests(unittest.TestCase):
    setUp = test_solver407.SnapshotTests.setUp

    def test_snapshot_metric_persisted(self):
        result = {'run_id': 'baseline', 'status': 'FEASIBLE', 'rows': [],
                  'performance': {'build_seconds': 0.5}}
        with patch('solver60.solve', return_value=result):
            actual = execute_snapshot(self.m, 1, 1)
        self.assertGreaterEqual(actual['performance']['snapshot_seconds'], 0)
        self.assertEqual(actual['performance']['build_seconds'], 0.5)
        with self.m.db() as c:
            stored = json.loads(c.execute('SELECT result FROM solver_runs').fetchone()[0])
        self.assertEqual(stored, actual)

    def test_no_solution_metric(self):
        with patch('solver60.solve', return_value={'status': 'INFEASIBLE', 'rows': []}):
            actual = execute_snapshot(self.m, 1, 1)
        self.assertGreaterEqual(actual['performance']['snapshot_seconds'], 0)
        with self.m.db() as c:
            self.assertIsNone(c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone())
