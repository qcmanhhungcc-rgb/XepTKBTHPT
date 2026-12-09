import unittest
from flexible_reserve_pairs11 import pair_edges, add_pairs, add_reserve
from solver_integration11 import Candidate, build_model

class ReservePairTests(unittest.TestCase):
    def test_same_unit(self): self.assertEqual(pair_edges([(1,0,'Chính khóa','a'),(2,0,'Chính khóa','b')]),[('a','b')])
    def test_other_unit(self): self.assertEqual(pair_edges([(1,0,'Chính khóa','a'),(2,1,'Chính khóa','b')]),[])
    def test_activity(self): self.assertEqual(pair_edges([(1,0,'Chính khóa','a'),(2,0,'Khác','b')]),[])
    def test_gap(self): self.assertEqual(pair_edges([(1,0,'Chính khóa','a'),(3,0,'Chính khóa','b')]),[])
    def test_flexible(self):
        for n in range(1,6): add_pairs(None,[],{'units':[{'block_length':n}]},[],{},'flexible')
    def test_conversion(self):
        with self.assertRaises(ValueError): add_pairs(None,[],{},[],{1:1},'flexible')
    def test_reserve(self):
        try: from ortools.sat.python import cp_model
        except ImportError: self.skipTest('OR-Tools unavailable')
        data=dict(slots=[dict(id=1,day=2,session='Sáng',period=1)],teachers=[dict(id=i,subject_id=1) for i in (1,2)],units=[dict(assignment_ids=[1])],assignments=[dict(assignment_id=1,plan_id=1)],plans=[dict(plan_id=1,subject_id=1)])
        cs=[Candidate(0,(1,),(('teacher',1,1),))]
        for present,blocked,expected in [(False,[],True),(True,[],False),(False,[('teacher',2,1)],False)]:
            m,v=build_model([1],cs)
            add_reserve(m,v,data,cs,dict(blocked=blocked,hard=[dict(source='reserve_rules',original=dict(subject_id=1),config=dict(value=1,present=present))]))
            self.assertEqual(cp_model.CpSolver().Solve(m)==cp_model.OPTIMAL,expected)
