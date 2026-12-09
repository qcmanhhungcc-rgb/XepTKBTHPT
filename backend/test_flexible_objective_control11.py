import unittest
from threading import Event
from ortools.sat.python import cp_model
from flexible_objective_control11 import solve_controlled, summarize, position_score
from solver_integration11 import Candidate

class ControlTests(unittest.TestCase):
    def test_cancel_before(self):
        e=Event(); e.set()
        _,status,cancelled=solve_controlled(cp_model.CpModel(),1,e)
        self.assertEqual(status,cp_model.UNKNOWN); self.assertTrue(cancelled)
    def test_solve(self):
        m=cp_model.CpModel(); x=m.new_bool_var('x'); m.maximize(x)
        s,status,cancelled=solve_controlled(m,1,Event())
        self.assertEqual(status,cp_model.OPTIMAL); self.assertEqual(s.value(x),1); self.assertFalse(cancelled)
    def test_timeout_argument(self):
        for v in (0,-1,float('nan'),float('inf'),121,True):
            with self.assertRaises(ValueError): solve_controlled(cp_model.CpModel(),v)
    def test_groups(self):
        self.assertEqual(summarize([dict(source='a',raw=2,coefficient=-3,weighted=-6),dict(source='a',raw=1,coefficient=2,weighted=2)]),{'a':-4})
    def test_mismatch(self):
        with self.assertRaises(ValueError): summarize([dict(source='a',raw=2,coefficient=3,weighted=5)])
    def test_position(self):
        data=dict(assignments=[dict(assignment_id=1,plan_id=1)],plans=[dict(plan_id=1,subject_id=7)],units=[dict(assignment_ids=[1])])
        c=Candidate(0,(2,),(('teacher',1,2),))
        self.assertEqual(position_score([c],data,dict(source='subject_rules',target_id=7,slot_id=2)),1)
