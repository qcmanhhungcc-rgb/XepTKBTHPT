import unittest
from unittest.mock import patch
from diagnosis503 import explain, preflight_report
from solver60 import execute_snapshot
import test_solver407

class DiagnosisTests(unittest.TestCase):
    def test_infeasible(self):
        self.assertTrue(explain('INFEASIBLE')['proven'])
    def test_unknown(self):
        self.assertFalse(explain('UNKNOWN')['proven'])
    def test_cancelled(self):
        self.assertFalse(explain('CANCELLED')['proven'])
    def test_invalid(self):
        self.assertEqual(explain('MODEL_INVALID')['code'], 'invalid_model')
    def test_success(self):
        self.assertIsNone(explain('FEASIBLE'))
        self.assertIsNone(explain('OPTIMAL'))
    def test_preflight(self):
        report=preflight_report(['issue']*21)
        self.assertEqual(report['total'],21)
        self.assertEqual(len(report['issues']),20)

class SnapshotDiagnosisTests(unittest.TestCase):
    setUp=test_solver407.SnapshotTests.setUp
    def test_no_publish(self):
        with patch('solver60.solve',return_value={'status':'UNKNOWN','rows':[]}):
            result=execute_snapshot(self.m,1,1)
        self.assertEqual(result['diagnosis']['code'],'undetermined')
        with self.m.db() as c:
            self.assertIsNone(c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone())
