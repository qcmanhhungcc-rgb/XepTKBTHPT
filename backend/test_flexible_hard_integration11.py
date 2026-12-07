import unittest
from flexible_hard_integration11 import load_project, model_for_project
import test_flexible_hard_constraints11 as fixtures

class IntegrationTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.HardInventoryTests('test_empty_readonly'); f.setUp(); self.addCleanup(f.doCleanups); self.db=f.db; self.sql=f.sql
    def load(self): return load_project(self.db,1)
    def test_readonly(self):
        b=self.db.read_bytes(); self.assertFalse(self.load()[2]['solver_ready']); self.assertEqual(b,self.db.read_bytes())
    def test_ban(self):
        for kind in ('teacher','class','subject','room'):
            self.sql(f"INSERT INTO {kind}_rules(project_id,target_id,slot_id,kind) VALUES(1,1,22,'Cấm tiết')")
        r,_,p=self.load(); self.assertEqual(p['applied_hard'],4); self.assertFalse(any(('teacher',1,22) in c.resources for c in r['candidates']))
    def test_activity(self):
        self.sql('INSERT INTO class_activities(project_id,class_id,activity_id,slot_id) VALUES(1,1,1,22)')
        r,_,_=self.load(); self.assertFalse(any(('class',1,22) in c.resources for c in r['candidates']))
    def test_fixed(self):
        self.sql('INSERT INTO fixed_lessons(project_id,assignment_id,slot_id) VALUES(1,1,22)')
        r,cs,p=self.load(); self.assertTrue(cs[0][1]); self.assertTrue(cs[0][0]); self.assertTrue(all(22 in r['candidates'][i].slots for i in cs[0][0]))
    def test_mandatory_subject(self):
        self.sql("INSERT INTO subject_rules(project_id,target_id,slot_id,kind) VALUES(1,1,22,'Bắt buộc dạy')")
        _,cs,_=self.load(); self.assertFalse(cs[0][1]); self.assertTrue(cs[0][0])
    def test_missing(self):
        self.sql("INSERT INTO fixed_lessons(project_id,assignment_id,slot_id) VALUES(1,1,22); INSERT INTO teacher_rules(project_id,target_id,slot_id,kind) VALUES(1,1,22,'Cấm tiết')")
        _,cs,p=self.load(); self.assertEqual(cs[0][0],()); self.assertFalse(p['step3b_precheck_ok'])
    def test_pending(self):
        self.sql("INSERT INTO teacher_rules(project_id,target_id,kind,limit_value) VALUES(1,1,'Tối đa tiết mỗi ngày',5)")
        self.assertEqual(self.load()[2]['pending_hard'],1)
    def test_model_infeasible(self):
        try: from ortools.sat.python import cp_model
        except ImportError: self.skipTest('OR-Tools unavailable')
        self.sql("INSERT INTO fixed_lessons(project_id,assignment_id,slot_id) VALUES(1,1,22); INSERT INTO teacher_rules(project_id,target_id,slot_id,kind) VALUES(1,1,22,'Cấm tiết')")
        _,m,_=model_for_project(self.db,1); self.assertEqual(cp_model.CpSolver().Solve(m),cp_model.INFEASIBLE)
