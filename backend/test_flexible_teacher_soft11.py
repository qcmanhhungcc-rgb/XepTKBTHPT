import unittest
from flexible_teacher_soft11 import add_teacher_soft
from solver_integration11 import Candidate
try:
    from ortools.sat.python import cp_model
except ImportError:
    cp_model=None

class TeacherSoftTests(unittest.TestCase):
    def test_invalid_audit(self):
        with self.assertRaises(ValueError): add_teacher_soft(None,[],{'term_id':1},{'candidates':[]},{'audit_valid':False})
    def test_mismatch(self):
        with self.assertRaises(ValueError): add_teacher_soft(None,[],{'term_id':1},{'candidates':[1]},{'audit_valid':True,'term_id':1})
    @unittest.skipIf(cp_model is None,'OR-Tools unavailable')
    def test_penalties(self):
        m=cp_model.CpModel(); slots=[dict(id=i,day=d,session=s,period=p) for i,d,s,p in [(1,2,'Sáng',1),(2,2,'Sáng',3),(3,2,'Chiều',1),(4,3,'Sáng',1)]]
        cs=[Candidate(0,(i,),(('teacher',7,i),)) for i in range(1,5)]; vs=[m.NewBoolVar('x') for c in cs]
        for v in vs:m.Add(v==1)
        expected={'compact':1,'compact_week':3,'spread':6,'avoid_both':1,'avoid_single':2,'avoid_overload':1,'max_session':1,'min_session':2,'max_run':0,'max_gap_session':1,'max_gap_week':1,'max_sessions':2,'max_days':1,'max_day':2}
        terms=[dict(source='teacher_limits',applicable=True,target_id=7,rule=k,config={'value':0 if 'gap' in k else 2 if k=='min_session' else 1},coefficient=80) for k in expected]
        terms.append(dict(terms[0],applicable=False,target_id=99))
        out=add_teacher_soft(m,vs,dict(term_id=1,slots=slots),dict(candidates=cs),dict(audit_valid=True,term_id=1,terms=terms))
        self.assertEqual(m.Validate(),''); s=cp_model.CpSolver(); self.assertEqual(s.Solve(m),cp_model.OPTIMAL)
        self.assertEqual({t['rule']:s.Value(e) for t,e in out},expected)
        self.assertFalse(m.Proto().HasField('objective'))
