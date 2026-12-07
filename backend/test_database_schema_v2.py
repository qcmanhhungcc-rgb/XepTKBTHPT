import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from migrations.schema_v1 import REQUIRED
from database_schema_v2 import migrate_copy

class SchemaV2Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.src=Path(t.name)/'v1.sqlite3'; self.dst=Path(t.name)/'v2.sqlite3'
        with closing(sqlite3.connect(self.src)) as c,c:
            for table,cols in REQUIRED.items():
                c.execute(f'CREATE TABLE {table} ('+', '.join('id INTEGER PRIMARY KEY' if k=='id' else f'"{k}"' for k in cols)+')')
            c.executescript("PRAGMA user_version=1; INSERT INTO terms(id) VALUES(1); INSERT INTO plans(id,term_id,class_id,subject_id,activity,periods,session) VALUES(1,1,1,1,'Học ôn',2,'Chiều'); INSERT INTO assignments(id,plan_id,teacher_id,periods) VALUES(1,1,1,1);")
    def sql(self,s):
        with closing(sqlite3.connect(self.src)) as c,c: c.executescript(s)
    def test_copy(self):
        before=self.src.read_bytes(); r=migrate_copy(self.src,self.dst)
        self.assertEqual(before,self.src.read_bytes()); self.assertEqual(r['version'],2)
        with closing(sqlite3.connect(self.dst)) as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],2)
            self.assertEqual(c.execute('SELECT periods FROM plans').fetchone()[0],2)
            self.assertEqual(c.execute('SELECT actual_periods,block_length FROM flexible_assignments').fetchone(),(6,3))
    def test_no_overwrite(self):
        self.dst.write_bytes(b'keep')
        with self.assertRaises(ValueError): migrate_copy(self.src,self.dst)
        self.assertEqual(self.dst.read_bytes(),b'keep')
    def test_no_repeat(self):
        migrate_copy(self.src,self.dst)
        with self.assertRaises(ValueError): migrate_copy(self.dst,self.dst.with_suffix('.new'))
    def test_invalid(self):
        self.sql("UPDATE plans SET session='Cả hai'")
        with self.assertRaises(ValueError): migrate_copy(self.src,self.dst)
        self.assertFalse(self.dst.exists())
    def test_shared(self):
        self.sql("INSERT INTO classes(id) VALUES(1),(2); INSERT INTO plans(id,term_id,class_id,subject_id,activity,periods,session) VALUES(2,1,2,1,'Học ôn',3,'Chiều'); INSERT INTO assignments(id,plan_id,teacher_id,periods) VALUES(2,2,1,3); INSERT INTO afternoon_groups(id,term_id,subject_id,teacher_id,activity,blocks,members) VALUES(1,1,1,1,'Học ôn',1,'[1,2]')")
        r=migrate_copy(self.src,self.dst); self.assertEqual(r['totals'][0]['teacher_periods'],12)
    def test_orphan(self):
        self.sql('INSERT INTO assignments(id,plan_id,periods) VALUES(2,99,1)')
        with self.assertRaises(ValueError): migrate_copy(self.src,self.dst)
        self.assertFalse(self.dst.exists())
    def test_zero(self):
        self.sql('UPDATE plans SET periods=0')
        migrate_copy(self.src,self.dst)
        with closing(sqlite3.connect(self.dst)) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM flexible_units').fetchone()[0],0)
