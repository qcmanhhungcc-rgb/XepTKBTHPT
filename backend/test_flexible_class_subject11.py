import unittest
from flexible_advanced_hard11 import classify, add_advanced
from flexible_class_subject11 import CLASS_LIMITS, SUBJECT_LIMITS
from solver_integration11 import Candidate, build_model

class ClassSubjectTests(unittest.TestCase):
    def test_classification(self):
        rules=[dict(stage='3C',source=s,rule=k) for s,keys in [('class_limits',CLASS_LIMITS),('subject_limits',SUBJECT_LIMITS)] for k in keys]
        self.assertEqual(classify({'hard':rules}),(rules,[]))
    def check(self,source,key,value,expected,positions=((2,1),(2,3)),occupied=()):
        try: from ortools.sat.python import cp_model
        except ImportError: self.skipTest('OR-Tools unavailable')
        slots=[dict(id=i,day=d,session='Sáng',period=p) for i,(d,p) in enumerate(positions,1)]
        data=dict(slots=slots,units=[dict(block_length=1,session='Sáng',assignment_ids=[1])],assignments=[dict(assignment_id=1,plan_id=1)],plans=[dict(plan_id=1,class_id=1,subject_id=1,activity='Chính khóa',session='Sáng')])
        cs=[Candidate(0,(i,),(('teacher',1,i),('class',1,i))) for i in range(1,len(slots)+1) if i not in occupied]
        m,v=build_model([len(cs)],cs)
        rules=[dict(stage='3C',source=source,rule=key,target_id=1,config={'value':value})]+[dict(stage='3B',source='class_activities',original=dict(class_id=1,slot_id=i)) for i in occupied]
        add_advanced(m,v,data,dict(candidates=cs),dict(hard=rules),morning_policy=False)
        self.assertEqual(m.Validate(),'')
        self.assertEqual(cp_model.CpSolver().Solve(m)==cp_model.OPTIMAL,expected)
    def test_gap(self): self.check('class_limits','no_gap',1,False)
    def test_gap_allowed(self): self.check('class_limits','max_gap_week',1,True)
    def test_start(self): self.check('class_limits','start_first',1,False,((2,2),))
    def test_activity(self): self.check('class_limits','no_gap',1,True,((2,1),(2,2),(2,3)),(2,))
    def test_class_min(self): self.check('class_limits','min_session',3,False)
    def test_subject_max(self): self.check('subject_limits','max_day',1,False)
    def test_subject_days(self): self.check('subject_limits','min_days',2,False)
    def test_subject_distance(self): self.check('subject_limits','min_distance',2,False,((2,1),(3,1)))
    def test_subject_distance_ok(self): self.check('subject_limits','min_distance',2,True,((2,1),(4,1)))
