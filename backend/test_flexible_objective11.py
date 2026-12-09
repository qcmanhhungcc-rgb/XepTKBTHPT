import unittest
from ortools.sat.python import cp_model
from flexible_objective11 import add_objective
from solver_integration11 import Candidate, build_model

class ObjectiveTests(unittest.TestCase):
    def setUp(self):
        self.data=dict(term_id=1,slots=[dict(id=i,day=2,session='Sáng',period=i) for i in (1,2)],plans=[dict(plan_id=1,class_id=1,subject_id=7)],assignments=[dict(assignment_id=1,plan_id=1)],units=[dict(assignment_ids=[1])],teachers=[dict(id=1,subject_id=7)])
        self.c=[Candidate(0,(i,),(('teacher',1,i),('class',1,i))) for i in (1,2)]
        self.m,self.v=build_model([1],self.c)
        self.rules=dict(occupied=[],blocked=[])
    def term(self,coefficient=-10):
        return dict(source='subject_rules',target_id=7,slot_id=2,rule='Ưu tiên tiết',applicable=True,coefficient=coefficient)
    def add(self,terms):
        return add_objective(self.m,self.v,self.data,dict(candidates=self.c),dict(audit_valid=True,term_id=1,terms=terms),self.rules)
    def solve(self):
        s=cp_model.CpSolver(); self.assertEqual(s.solve(self.m),cp_model.OPTIMAL); return s
    def test_empty(self):
        self.assertEqual(self.add([]),[]); self.assertFalse(self.m.has_objective())
    def test_zero(self):
        self.assertEqual(self.add([self.term(0)]),[]); self.assertFalse(self.m.has_objective())
    def test_signed(self):
        self.add([self.term()]); s=self.solve(); self.assertEqual(s.value(self.v[1]),1); self.assertEqual(s.objective_value,-10)
    def test_hard(self):
        self.m.add(self.v[1]==0); self.add([self.term()]); self.assertEqual(self.solve().value(self.v[0]),1)
    def test_duplicate(self):
        with self.assertRaises(ValueError): self.add([self.term(),self.term()])
    def test_existing(self):
        self.m.minimize(self.v[0]);
        with self.assertRaises(ValueError): self.add([])
    def test_invalid_coefficient(self):
        with self.assertRaises(ValueError): self.add([self.term(1.5)])
    def test_reserve(self):
        t=dict(source='reserve_rules',target_id=7,rule='reserve',applicable=True,coefficient=10,config=dict(value=1,present=False))
        self.add([t]); self.assertEqual(self.solve().objective_value,10)
    def test_infeasible(self):
        self.m.add(self.v[0]==0); self.m.add(self.v[1]==0); self.add([self.term()]); self.assertEqual(cp_model.CpSolver().solve(self.m),cp_model.INFEASIBLE)
