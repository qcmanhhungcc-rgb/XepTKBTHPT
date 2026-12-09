import unittest
from flexible_class_subject_soft11 import add_class_subject_soft
from solver_integration11 import Candidate
try:
    from ortools.sat.python import cp_model
except ImportError:
    cp_model=None

class ClassSubjectSoftTests(unittest.TestCase):
    def test_invalid(self):
        with self.assertRaises(ValueError): add_class_subject_soft(None,[],{'term_id':1},{'candidates':[]},{'audit_valid':False})
    def test_mismatch(self):
        with self.assertRaises(ValueError): add_class_subject_soft(None,[],{'term_id':1},{'candidates':[1]},{'audit_valid':True,'term_id':1})
    def test_empty(self):
        self.assertEqual(add_class_subject_soft(None,[],dict(term_id=1,slots=[],assignments=[],plans=[],units=[]),dict(candidates=[]),dict(audit_valid=True,term_id=1,terms=[])),[])
    @unittest.skipIf(cp_model is None,'OR-Tools unavailable')
    def test_shared_and_signed(self):
        m=cp_model.CpModel(); v=m.NewBoolVar('x'); m.Add(v==1)
        data=dict(term_id=1,slots=[dict(id=i,day=2,session='Sáng',period=i) for i in (1,2,3)],plans=[dict(plan_id=i,class_id=i,subject_id=7) for i in (1,2)],assignments=[dict(assignment_id=i,plan_id=i) for i in (1,2)],units=[dict(assignment_ids=[1,2])])
        terms=[dict(source='class_limits',target_id=1,rule='compact',config={},applicable=True,coefficient=1),dict(source='subject_limits',target_id=7,rule='spread',config={},applicable=True,coefficient=1)]
        out=add_class_subject_soft(m,[v],data,dict(candidates=[Candidate(0,(3,),())]),dict(audit_valid=True,term_id=1,terms=terms),[(1,1)])
        s=cp_model.CpSolver(); self.assertEqual(s.Solve(m),cp_model.OPTIMAL)
        self.assertEqual([(t['class_id'],t['rule'],s.Value(e)) for t,e in out],[(1,'compact',1),(1,'spread',-3),(2,'spread',-3)])
        self.assertFalse(m.has_objective())
