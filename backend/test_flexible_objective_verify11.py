import unittest
from types import SimpleNamespace
from flexible_objective_verify11 import score

class IndependentTests(unittest.TestCase):
    def setUp(self):
        self.data=dict(slots=[dict(id=i,day=2,session='Sáng',period=i) for i in (1,2,3)], assignments=[dict(assignment_id=1,plan_id=1,teacher_id=1)],plans=[dict(plan_id=1,class_id=1,subject_id=7)],units=[dict(assignment_ids=[1])],teachers=[dict(id=1,subject_id=7)])
        self.rules=dict(occupied=[],blocked=[])
        self.selected=[SimpleNamespace(unit=0,slots=(1,3))]
    def check_score(self,src,k,expected,target=1,**cfg):
        self.assertEqual(score(self.data,self.rules,self.selected,dict(source=src,rule=k,target_id=target,class_id=1,config=cfg)),expected)
    def test_teacher_gap(self): self.check_score('teacher_limits','compact',1)
    def test_class_gap(self): self.check_score('class_limits','compact',1)
    def test_activity(self):
        self.rules['occupied']=[(1,2)]; self.check_score('class_limits','compact',0)
    def test_subject_early(self): self.check_score('subject_limits','early',2,7)
    def test_reserve(self): self.check_score('reserve_rules','reserve',2,7,value=1,present=False)
    def test_subject_spread(self): self.check_score('subject_limits','spread',-3,7)
    def test_teacher_limit(self): self.check_score('teacher_limits','max_session',1,value=1)
    def test_unknown(self):
        with self.assertRaises(ValueError): self.check_score('teacher_limits','unknown',0)
