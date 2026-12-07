import unittest
import test_flexible_timeframe11 as fixtures
from flexible_assignment11 import inspect_assignments

class AssignmentTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.FlexibleTimeframeTests('test_grid'); f.setUp(); self.addCleanup(f.doCleanups); self.dst=f.dst
    def report(self, edits=(), plans=()): return inspect_assignments(self.dst,1,edits,plans)
    def test_original(self):
        r=self.report(); self.assertTrue(r['draft_consistent']); self.assertEqual(r['totals']['assignment_periods'],6); self.assertTrue(r['assignments'][0]['legacy_c123'])
    def test_missing(self): self.assertEqual(self.report([dict(assignment_id=1,actual_periods=3)])['totals']['missing_periods'],3)
    def test_excess(self): self.assertEqual(self.report([dict(assignment_id=1,actual_periods=9)])['totals']['excess_periods'],3)
    def test_mismatch(self): self.assertEqual(self.report([dict(assignment_id=1,block_length=2)])['block_mismatches'],1)
    def test_coordinated(self):
        r=self.report([dict(assignment_id=1,block_length=1)],[dict(plan_id=1,block_length=1,session='Cả hai')]); self.assertTrue(r['draft_consistent']); self.assertFalse(r['assignments'][0]['legacy_c123'])
    def test_invalid(self):
        for e in (dict(assignment_id=1,actual_periods=True),dict(assignment_id=1,actual_periods=5),dict(assignment_id=1,teacher_id=2),dict(assignment_id=99)):
            with self.subTest(e=e),self.assertRaises(ValueError): self.report([e])
    def test_duplicate(self):
        with self.assertRaises(ValueError): self.report([dict(assignment_id=1)]*2)
    def test_shortage(self): self.assertEqual(self.report([dict(assignment_id=1,actual_periods=15)])['structural_shortages'],1)
    def test_readonly(self):
        before=self.dst.read_bytes(); self.report([dict(assignment_id=1,actual_periods=0)]); self.assertEqual(before,self.dst.read_bytes())
