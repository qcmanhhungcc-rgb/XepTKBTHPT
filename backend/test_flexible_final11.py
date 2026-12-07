import unittest
from flexible_final11 import compile_draft, inspect_final
import test_flexible_groups11 as fixtures

class FinalTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.GroupTests('test_original'); f.setUp(); self.addCleanup(f.doCleanups); self.db=f.dst
    def test_original(self):
        r=inspect_final(self.db,1); self.assertTrue(r['ready']); self.assertEqual(r['totals']['teacher_periods'],12)
    def test_remove(self): self.assertEqual(inspect_final(self.db,1,groups=[])['totals']['teacher_periods'],15)
    def test_coordinated(self):
        r=inspect_final(self.db,1,[dict(plan_id=1,actual_periods=3)],[dict(assignment_id=1,actual_periods=3)],[]); self.assertTrue(r['ready']); self.assertEqual(r['totals']['teacher_periods'],12)
    def test_mismatch(self): self.assertFalse(inspect_final(self.db,1,[dict(plan_id=1,actual_periods=3)])['ready'])
    def test_excess(self):
        with self.assertRaises(ValueError): inspect_final(self.db,1,groups=[dict(assignment_ids=[1,2],actual_periods=9)])
    def test_readonly(self):
        b=self.db.read_bytes(); inspect_final(self.db,1); self.assertEqual(b,self.db.read_bytes())
    def test_both_sessions(self):
        from flexible_repository11 import read_term
        d=read_term(self.db,1)
        for s in d['slots']: s['activity']='Linh hoạt'
        d['slots'].append(dict(id=99,term_id=1,day=2,session='Sáng',period=1,activity='Chính khóa'))
        r=compile_draft(d,[dict(plan_id=1,actual_periods=1,block_length=1,session='Cả hai',activity='Chính khóa')],[dict(assignment_id=1,actual_periods=1,block_length=1)],[])
        self.assertTrue(r['ready']); self.assertEqual(r['totals']['assignment_periods'],10)
    def test_shortage(self):
        r=inspect_final(self.db,1,[dict(plan_id=1,actual_periods=12)],[dict(assignment_id=1,actual_periods=12)],[]); self.assertFalse(r['ready']); self.assertTrue(r['structural_shortages'])
