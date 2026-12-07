import unittest
import test_flexible_timeframe11 as fixtures
from flexible_plan11 import inspect_plan

class FlexiblePlanTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.FlexibleTimeframeTests('test_grid'); f.setUp(); self.addCleanup(f.doCleanups); self.dst=f.dst
    def report(self,*edits): return inspect_plan(self.dst,1,edits)
    def test_original(self):
        r=self.report(); self.assertEqual(r['totals']['plan_periods'],6); self.assertEqual(r['structural_shortages'],0); self.assertTrue(r['plans'][0]['legacy_c123'])
    def test_draft(self):
        r=self.report(dict(plan_id=1,actual_periods=8,block_length=2)); self.assertEqual(r['totals']['missing_periods'],2); self.assertEqual(r['changed_plans'],1); self.assertFalse(r['persisted'])
    def test_excess(self):
        self.assertEqual(self.report(dict(plan_id=1,actual_periods=3))['totals']['excess_periods'],3)
    def test_both(self):
        r=self.report(dict(plan_id=1,session='Cả hai',block_length=1)); self.assertEqual(r['plans'][0]['disjoint_capacity'],10)
    def test_shortage(self):
        self.assertEqual(self.report(dict(plan_id=1,actual_periods=12))['structural_shortages'],1)
    def test_invalid(self):
        for e in (dict(plan_id=1,actual_periods=5),dict(plan_id=1,block_length=0),dict(plan_id=1,actual_periods=True),dict(plan_id=1,activity='bad'),dict(plan_id=1,session='bad')):
            with self.subTest(e=e),self.assertRaises(ValueError): self.report(e)
    def test_unknown(self):
        for e in (dict(plan_id=99),dict(plan_id=1,class_id=2)):
            with self.assertRaises(ValueError): self.report(e)
    def test_duplicate(self):
        with self.assertRaises(ValueError): self.report(dict(plan_id=1),dict(plan_id=1))
    def test_readonly(self):
        before=self.dst.read_bytes(); self.report(dict(plan_id=1,actual_periods=0)); self.assertEqual(before,self.dst.read_bytes()); self.assertEqual(self.report()['totals']['plan_periods'],6)
