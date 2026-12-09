import unittest
from flexible_advanced_hard11 import basic_buckets, classify, BASIC_LIMITS, add_advanced
from solver_integration11 import Candidate, build_model

class BasicLimitsTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(slots=[dict(id=i,day=2,session='Sáng' if i<3 else 'Chiều',period=i if i<3 else 1) for i in (1,2,3)], units=[dict(assignment_ids=[1,2],block_length=2,session='Sáng')], assignments=[dict(assignment_id=i,plan_id=i) for i in (1,2)], plans=[dict(plan_id=i,subject_id=9,class_id=i,activity='Chính khóa',session='Sáng') for i in (1,2)])
        self.cs=[Candidate(0,(1,2),tuple((k,t,s) for k,t in [('teacher',7),('room',8),('class',1),('class',2)] for s in (1,2))),Candidate(0,(3,),(('teacher',7,3),))]
    def rule(self,kind='teacher',target=7,day=False):
        return dict(stage='3C',source=kind+'_rules',kind=kind,target_id=target,rule=BASIC_LIMITS[0 if day else 1],value=1)
    def test_teacher_session(self): self.assertEqual(basic_buckets(self.data,self.cs,self.rule()),{(2,'Sáng'):[0,0],(2,'Chiều'):[1]})
    def test_day(self): self.assertEqual(basic_buckets(self.data,self.cs,self.rule(day=True)),{(2,''):[0,0,1]})
    def test_shared_subject(self): self.assertEqual(basic_buckets(self.data,self.cs[:1],self.rule('subject',9)),{(2,'Sáng'):[0,0]})
    def test_class_room(self):
        for k,t in [('class',2),('room',8)]: self.assertEqual(basic_buckets(self.data,self.cs[:1],self.rule(k,t)),{(2,'Sáng'):[0,0]})
    def test_absent(self): self.assertEqual(basic_buckets(self.data,self.cs,self.rule(target=99)),{})
    def test_classify(self):
        rs=[self.rule(k) for k in ('teacher','class','subject','room')]+[dict(stage='3C',source='teacher_limits',rule='avoid_overload')]
        self.assertEqual(classify(dict(hard=rs)),(rs,[]))
    def test_cp_sat(self):
        try: from ortools.sat.python import cp_model
        except ImportError: self.skipTest('OR-Tools unavailable')
        for rule in [self.rule(),dict(stage='3C',source='teacher_limits',rule='avoid_overload',target_id=7,config={'value':1})]:
            m,v=build_model([1],self.cs[:1]); add_advanced(m,v,self.data,dict(candidates=self.cs[:1]),dict(hard=[rule]),morning_policy=False)
            self.assertEqual(cp_model.CpSolver().Solve(m),cp_model.INFEASIBLE)
