import unittest
from flexible_advanced_hard11 import classify, add_advanced
from solver_integration11 import Candidate, build_model

class AdvancedTests(unittest.TestCase):
    def test_classify(self):
        a=dict(stage='3C',source='teacher_limits',rule='max_session'); b=dict(stage='3C',source='reserve_rules')
        self.assertEqual(classify({'hard':[a,b,dict(stage='3B')]}),([a],[b]))
    def test_unsupported(self):
        with self.assertRaises(ValueError): add_advanced(None,(),{}, {}, {'hard':[dict(stage='3C',source='reserve_rules')]})
    def solve(self,limit,pairs,expected):
        try: from ortools.sat.python import cp_model
        except ImportError: self.skipTest('OR-Tools unavailable')
        slots=[dict(id=i,day=2,session='Sáng',period=i) for i in (1,2)]
        data=dict(slots=slots,units=[dict(block_length=1,session='Sáng',assignment_ids=[1])],assignments=[dict(assignment_id=1,plan_id=1)],plans=[dict(plan_id=1,class_id=1,subject_id=1,activity='Chính khóa',session='Sáng')])
        cs=[Candidate(0,(i,),(('teacher',1,i),('class',1,i))) for i in (1,2)]
        m,v=build_model([2],cs)
        rules=[dict(stage='3C',source='teacher_limits',rule='max_session',target_id=1,config={'value':limit})]
        if pairs: rules.append(dict(stage='3C',source='double_period_rules',original=dict(subject_id=1,pairs=1)))
        add_advanced(m,v,data,dict(candidates=cs),dict(hard=rules))
        self.assertEqual(cp_model.CpSolver().Solve(m)==cp_model.OPTIMAL,expected)
    def test_pair(self): self.solve(2,True,True)
    def test_limit(self): self.solve(1,True,False)
    def test_default(self): self.solve(2,False,False)
