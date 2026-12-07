import unittest
from flexible_teacher_conflict11 import isolate

class ConflictTests(unittest.TestCase):
    def test_core(self):
        r=isolate(range(5),lambda x:'INFEASIBLE' if {1,3}<=set(x) else 'OPTIMAL')
        self.assertEqual(r['core'],[1,3]); self.assertTrue(r['minimal'])
    def test_unknown(self):
        r=isolate([0,1],lambda x:'INFEASIBLE' if len(x)==2 else 'UNKNOWN' if x else 'OPTIMAL')
        self.assertEqual(r['core'],[0,1]); self.assertFalse(r['minimal'])
    def test_baseline(self):
        self.assertEqual(isolate([0],lambda x:'INFEASIBLE')['reason'],'baseline_not_proven_feasible')
    def test_budget(self):
        r=isolate([0,1],lambda x:'INFEASIBLE' if x else 'OPTIMAL',2)
        self.assertEqual(len(r['trials']),2); self.assertFalse(r['minimal'])
