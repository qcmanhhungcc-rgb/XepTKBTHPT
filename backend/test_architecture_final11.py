"""End-to-end legacy projection contract, using an isolated synthetic SQLite file."""
import unittest
import test_database_compat11
from database_compat11 import preview
from solver_integration11 import compile_preview, build_model
from test_solver_integration11 import cp_model


class ArchitectureFinal(unittest.TestCase):
    def setUp(self):
        fixture = test_database_compat11.CompatibilityTests('test_effective')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.path = fixture.path
        fixture.sql("INSERT INTO classes(id) VALUES(1),(2); INSERT INTO plans(id,term_id,class_id,subject_id,activity,periods,session) VALUES(2,1,2,1,'Học ôn',2,'Chiều'); INSERT INTO assignments(id,plan_id,teacher_id,periods) VALUES(2,2,1,2); INSERT INTO afternoon_groups(id,term_id,subject_id,teacher_id,activity,blocks,members) VALUES(1,1,1,1,'Học ôn',1,'[1,2]')")
        for day in (2,3,4):
            for p in (1,2,3):
                fixture.sql(f"INSERT INTO slots(id,term_id,day,session,period,activity) VALUES({day*10+p},1,{day},'Chiều',{p},'Học ôn')")

    def test_projection_contract(self):
        before = self.path.read_bytes()
        r = preview(self.path,1)
        self.assertTrue(r['ready'], r['errors'])
        self.assertEqual(r['totals'],dict(plan_periods=12,assignment_periods=12,teacher_periods=9))
        counts,candidates = compile_preview(r)
        self.assertEqual(sum(counts),3)
        self.assertEqual(len(candidates),9)
        self.assertEqual(self.path.read_bytes(),before)

    def test_restriction_contract(self):
        r = preview(self.path,1)
        _, candidates = compile_preview(r, blocked=[('teacher',1,21)])
        self.assertEqual(len(candidates),6)
        self.assertTrue(all(21 not in c.slots for c in candidates))

    @unittest.skipIf(cp_model is None,'OR-Tools unavailable')
    def test_end_to_end(self):
        counts,candidates = compile_preview(preview(self.path,1))
        model,variables = build_model(counts,candidates)
        solver = cp_model.CpSolver()
        self.assertEqual(solver.Solve(model),cp_model.OPTIMAL)
        chosen = [c for c,v in zip(candidates,variables) if solver.Value(v)]
        self.assertEqual(len(chosen),3)
        resources = [r for c in chosen for r in c.resources]
        self.assertEqual(len(resources),len(set(resources)))

    @unittest.skipIf(cp_model is None,'OR-Tools unavailable')
    def test_end_to_end_infeasible(self):
        model,_ = build_model(*compile_preview(preview(self.path,1),blocked=[('teacher',1,21)]))
        self.assertEqual(cp_model.CpSolver().Solve(model),cp_model.INFEASIBLE)
