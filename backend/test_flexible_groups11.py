import unittest
import test_database_schema_v2 as fixtures
from database_schema_v2 import migrate_copy
from flexible_groups11 import inspect_groups

class GroupTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.SchemaV2Tests('test_copy'); f.setUp(); self.addCleanup(f.doCleanups); self.dst=f.dst
        f.sql("INSERT INTO classes(id) VALUES(1),(2); INSERT INTO plans(id,term_id,class_id,subject_id,activity,periods,session) VALUES(2,1,2,1,'Học ôn',3,'Chiều'); INSERT INTO assignments(id,plan_id,teacher_id,periods) VALUES(2,2,1,3); INSERT INTO afternoon_groups(id,term_id,subject_id,teacher_id,activity,blocks,members) VALUES(1,1,1,1,'Học ôn',1,'[1,2]')")
        for d in (2,3,4):
            for p in (1,2,3): f.sql(f"INSERT INTO slots(id,term_id,day,session,period,activity) VALUES({d*10+p},1,{d},'Chiều',{p},'Học ôn')")
        migrate_copy(f.src,self.dst)
    def report(self,g=None): return inspect_groups(self.dst,1,g)
    def test_original(self):
        r=self.report(); self.assertEqual(r['totals']['teacher_periods'],12); self.assertEqual(r['groups'],1); self.assertEqual(r['structural_shortages'],0)
    def test_remove(self): self.assertEqual(self.report([])['totals']['teacher_periods'],15)
    def test_expand(self): self.assertEqual(self.report([dict(assignment_ids=[1,2],actual_periods=6)])['totals']['teacher_periods'],9)
    def test_excess(self):
        with self.assertRaises(ValueError): self.report([dict(assignment_ids=[1,2],actual_periods=9)])
    def test_indivisible(self):
        with self.assertRaises(ValueError): self.report([dict(assignment_ids=[1,2],actual_periods=2)])
    def test_duplicate(self):
        with self.assertRaises(ValueError): self.report([dict(assignment_ids=[1,1],actual_periods=3)])
    def test_unknown(self):
        with self.assertRaises(ValueError): self.report([dict(assignment_ids=[1,99],actual_periods=3)])
    def test_readonly(self):
        before=self.dst.read_bytes(); self.report([]); self.assertEqual(before,self.dst.read_bytes())
