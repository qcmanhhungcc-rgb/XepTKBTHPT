import unittest
import sqlite3
from contextlib import closing
from flexible_hard_constraints11 import read_constraints
import test_flexible_groups11 as fixtures

class HardInventoryTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.GroupTests('test_original'); f.setUp(); self.addCleanup(f.doCleanups); self.db=f.dst
        self.sql("INSERT INTO projects(id,term_id) VALUES(1,1),(2,1); INSERT INTO teachers(id) VALUES(1); INSERT INTO subjects(id) VALUES(1); INSERT INTO rooms(id) VALUES(1); INSERT INTO activities(id) VALUES(1)")
    def sql(self,s):
        with closing(sqlite3.connect(self.db)) as c,c: c.executescript(s)
    def report(self): return read_constraints(self.db,1)
    def test_empty_readonly(self):
        b=self.db.read_bytes(); r=self.report(); self.assertTrue(r['inventory_valid']); self.assertFalse(r['solver_ready']); self.assertEqual(b,self.db.read_bytes())
    def test_position_scope(self):
        for k in ('teacher','class','subject','room'):
            self.sql(f"INSERT INTO {k}_rules(project_id,target_id,slot_id,kind) VALUES(1,1,21,'Cấm tiết'),(2,1,22,'Cấm tiết')")
        r=self.report(); self.assertEqual(len(r['blocked']),4); self.assertTrue(all(x[2]==21 for x in r['blocked']))
    def test_soft_and_limit(self):
        self.sql("INSERT INTO teacher_rules(project_id,target_id,slot_id,kind,weight) VALUES(1,1,21,'Ưu tiên tiết',50); INSERT INTO teacher_rules(project_id,target_id,kind,limit_value) VALUES(1,1,'Tối đa tiết mỗi ngày',5)")
        r=self.report(); self.assertEqual(len(r['soft']),1); self.assertEqual(r['hard'][0]['stage'],'3C')
    def test_advanced(self):
        self.sql('''INSERT INTO teacher_limits VALUES(1,1,'{"max_day":{"mode":"hard","value":5,"weight":90},"compact":{"mode":"soft","weight":80}}')''')
        r=self.report(); self.assertEqual(len(r['hard']),1); self.assertEqual(len(r['soft']),1)
    def test_unknown(self):
        self.sql("INSERT INTO teacher_rules(project_id,target_id,slot_id,kind) VALUES(1,1,21,'unknown')")
        self.assertFalse(self.report()['inventory_valid'])
    def test_conflict(self):
        self.sql("INSERT INTO teacher_rules(project_id,target_id,slot_id,kind) VALUES(1,1,21,'Cấm tiết'),(1,1,21,'Bắt buộc dạy')")
        self.assertFalse(self.report()['inventory_valid'])
    def test_fixed_activity(self):
        self.sql("INSERT INTO fixed_lessons(project_id,assignment_id,slot_id) VALUES(1,1,21); INSERT INTO class_activities(project_id,class_id,activity_id,slot_id) VALUES(1,1,1,22)")
        r=self.report(); self.assertTrue(r['inventory_valid']); self.assertEqual(r['occupied'],[(1,22)]); self.assertEqual(len(r['hard']),2)
    def test_invalid_slot(self):
        self.sql("INSERT INTO fixed_lessons(project_id,assignment_id,slot_id) VALUES(1,1,999)")
        self.assertFalse(self.report()['inventory_valid'])
    def test_unknown_project(self):
        with self.assertRaises(ValueError): read_constraints(self.db,99)
