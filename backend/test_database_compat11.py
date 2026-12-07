from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from migrations.schema_v1 import REQUIRED
from database_compat11 import preview


class CompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'legacy.sqlite3'
        with closing(sqlite3.connect(self.path)) as c, c:
            for table, cols in REQUIRED.items():
                c.execute(f'CREATE TABLE {table} ('+', '.join(f'"{k}"' for k in cols)+')')
            c.execute('PRAGMA user_version=1')
            c.execute('INSERT INTO terms(id) VALUES (1)')
            c.execute("INSERT INTO plans(id,term_id,class_id,subject_id,activity,periods,session) VALUES(1,1,1,1,'Học ôn',2,'Chiều')")
            c.execute('INSERT INTO assignments(id,plan_id,teacher_id,periods) VALUES(1,1,1,1)')
    def sql(self, sql):
        with closing(sqlite3.connect(self.path)) as c, c: c.executescript(sql)
    def test_effective(self):
        r=preview(self.path,1)
        self.assertTrue(r['ready']); self.assertEqual(r['assignments'][0]['periods'],1)
        self.assertEqual(r['totals']['assignment_periods'],6)
    def test_repeat_readonly(self):
        before=self.path.read_bytes()
        self.assertEqual(preview(self.path,1),preview(self.path,1))
        self.assertEqual(before,self.path.read_bytes())
    def test_mismatch(self):
        self.sql('UPDATE plans SET periods=4; INSERT INTO assignments(id,plan_id,teacher_id,periods) VALUES(2,1,2,1)')
        self.assertFalse(preview(self.path,1)['ready'])
    def test_zero(self):
        self.sql('UPDATE plans SET periods=0')
        self.assertEqual(preview(self.path,1)['totals']['assignment_periods'],0)
    def test_unknown_term(self):
        with self.assertRaises(ValueError): preview(self.path,2)
    def test_future(self):
        self.sql('PRAGMA user_version=2')
        with self.assertRaises(ValueError): preview(self.path,1)
    def test_both(self):
        self.sql("UPDATE plans SET session='Cả hai'")
        self.assertFalse(preview(self.path,1)['ready'])
    def test_group(self):
        self.sql("INSERT INTO classes(id) VALUES(1),(2); INSERT INTO plans(id,term_id,class_id,subject_id,activity,periods,session) VALUES(2,1,2,1,'Học ôn',3,'Chiều'); INSERT INTO assignments(id,plan_id,teacher_id,periods) VALUES(2,2,1,3); INSERT INTO afternoon_groups(id,term_id,subject_id,teacher_id,activity,blocks,members) VALUES(1,1,1,1,'Học ôn',1,'[1,2]')")
        r=preview(self.path,1)
        self.assertTrue(r['ready']); self.assertEqual(r['totals']['teacher_periods'],12)
    def test_bad_group(self):
        self.sql("INSERT INTO afternoon_groups(id,term_id,members) VALUES(1,1,'[1,1]')")
        self.assertFalse(preview(self.path,1)['ready'])
    def test_slot_identity(self):
        self.sql("INSERT INTO slots(id,term_id,day,session,period,activity) VALUES(99,1,2,'Chiều',1,'Học ôn')")
        self.assertEqual(preview(self.path,1)['slots'][0]['id'],99)
