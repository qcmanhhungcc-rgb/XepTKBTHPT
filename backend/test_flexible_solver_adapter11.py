import unittest
from copy import deepcopy
from flexible_solver_adapter11 import adapt,load,model_for
from flexible_repository11 import read_term
import test_flexible_groups11 as fixtures

class AdapterTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.GroupTests('test_original'); f.setUp(); self.addCleanup(f.doCleanups); self.db=f.dst
    def test_totals(self):
        r=load(self.db,1); self.assertEqual(r['totals']['teacher_periods'],12); self.assertEqual(sum(r['counts']),4)
    def test_readonly(self):
        b=self.db.read_bytes(); load(self.db,1); self.assertEqual(b,self.db.read_bytes())
    def test_deterministic(self):
        d=read_term(self.db,1); b=deepcopy(d); self.assertEqual(adapt(d),adapt(d)); self.assertEqual(d,b)
    def test_ban(self):
        d=read_term(self.db,1); r=adapt(d); c=r['candidates'][0]; b=adapt(d,blocked=[c.resources[0]]); self.assertLess(len(b['candidates']),len(r['candidates']))
    def test_totals_mismatch(self):
        d=read_term(self.db,1); d['totals']['teacher_periods']+=1
        with self.assertRaises(ValueError): adapt(d)
    def test_model(self):
        try: import ortools
        except ImportError: self.skipTest('OR-Tools unavailable')
        r,(m,v)=model_for(self.db,1); self.assertEqual(len(v),len(r['candidates'])); self.assertFalse(m.Validate())
