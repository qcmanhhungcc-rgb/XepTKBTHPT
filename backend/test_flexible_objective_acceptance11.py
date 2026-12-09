import unittest
from ortools.sat.python import cp_model
from flexible_objective11 import add_objective
from flexible_objective_verify11 import score
from flexible_objective_control11 import solve_controlled
from solver_integration11 import Candidate, build_model


class AcceptanceTests(unittest.TestCase):
    def fixture(self):
        data = dict(term_id=1, slots=[dict(id=i, day=2, session='Sáng', period=i) for i in range(1,4)],
                    plans=[dict(plan_id=1,class_id=1,subject_id=7)],
                    assignments=[dict(assignment_id=1,plan_id=1,teacher_id=1)],
                    units=[dict(assignment_ids=[1])], teachers=[dict(id=1,subject_id=7)])
        cs = [Candidate(0,(i,),(('teacher',1,i),('class',1,i))) for i in range(1,4)]
        return data, cs, dict(occupied=[],blocked=[])

    def test_combined(self):
        data,cs,rules=self.fixture()
        def term(src,target,rule,coefficient,**extra):
            return dict(source=src,target_id=target,rule=rule,coefficient=coefficient,applicable=True,config={},**extra)
        ts=[term('teacher_limits',1,'compact',10),term('class_limits',1,'compact',10),
            term('subject_limits',7,'early',2),term('subject_rules',7,'Ưu tiên tiết',-1,slot_id=1),
            dict(term('reserve_rules',7,'reserve',3),config=dict(value=1,present=False))]
        for forced in (None,(1,3)):
            m,vs=build_model([2],cs)
            if forced:
                for c,v in zip(cs,vs): m.add(v==int(c.slots[0] in forced))
            terms=add_objective(m,vs,data,dict(candidates=cs),dict(audit_valid=True,term_id=1,terms=ts),rules)
            s,status,_=solve_controlled(m,5)
            self.assertEqual(status,cp_model.OPTIMAL)
            selected=[c for c,v in zip(cs,vs) if s.value(v)]
            self.assertEqual(len(terms),5)
            total=0
            for t,e in terms:
                raw=score(data,rules,selected,t)
                self.assertEqual(s.value(e),raw)
                total+=raw*t['coefficient']
            self.assertEqual(total,s.objective_value)
            self.assertEqual(total,29 if forced else 7)

    def test_coefficient_bound(self):
        data,cs,rules=self.fixture(); m,vs=build_model([2],cs)
        t=dict(source='subject_rules',target_id=7,rule='Ưu tiên tiết',slot_id=1,coefficient=1<<53,applicable=True)
        with self.assertRaises(ValueError):
            add_objective(m,vs,data,dict(candidates=cs),dict(audit_valid=True,term_id=1,terms=[t]),rules)

    def test_tiny_search_budget(self):
        m=cp_model.CpModel(); xs=[m.new_bool_var(str(i)) for i in range(100)]
        m.maximize(sum(xs)); s,status,cancelled=solve_controlled(m,0.000001)
        self.assertEqual(s.parameters.max_time_in_seconds,0.000001)
        self.assertIn(status,(cp_model.UNKNOWN,cp_model.FEASIBLE,cp_model.OPTIMAL))
        self.assertFalse(cancelled)
