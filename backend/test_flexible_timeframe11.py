import unittest
import sqlite3
from contextlib import closing
import test_database_schema_v2 as fixtures
from database_schema_v2 import migrate_copy
from flexible_timeframe11 import inspect_term

class FlexibleTimeframeTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.SchemaV2Tests('test_copy'); f.setUp(); self.addCleanup(f.doCleanups)
        self.src,self.dst=f.src,f.dst
        for day in (2,3):
            for p in range(1,6):
                f.sql(f"INSERT INTO slots(id,term_id,day,session,period,activity) VALUES({day*10+p},1,{day},'Chiều',{p},'Học ôn')")
        migrate_copy(self.src,self.dst)
    def sql(self,s):
        with closing(sqlite3.connect(self.dst)) as c,c: c.execute(s)
    def report(self): return inspect_term(self.dst,1)
    def test_legacy(self):
        u=self.report()['units'][0]; self.assertEqual(u['candidate_blocks'],((21,22,23),(31,32,33))); self.assertEqual(u['disjoint_capacity'],2)
    def test_readonly(self):
        before=self.dst.read_bytes(); self.assertEqual(self.report(),self.report()); self.assertEqual(before,self.dst.read_bytes())
    def test_missing(self):
        self.sql('DELETE FROM slots WHERE id=22'); self.assertEqual(self.report()['structural_shortages'],1)
    def test_disabled(self):
        self.sql("UPDATE slots SET activity='Không sử dụng' WHERE id=22"); self.assertEqual(self.report()['structural_shortages'],1)
    def test_flexible(self):
        self.sql('UPDATE flexible_units SET legacy_c123=0,block_length=2'); u=self.report()['units'][0]; self.assertEqual(len(u['candidate_blocks']),8); self.assertEqual(u['disjoint_capacity'],4)
    def test_official_afternoon(self):
        for table in ('plans','flexible_units'): self.sql(f"UPDATE {table} SET activity='Chính khóa'")
        self.sql("UPDATE slots SET activity='Chính khóa'"); self.sql('UPDATE flexible_units SET legacy_c123=0,block_length=1'); self.assertEqual(self.report()['units'][0]['disjoint_capacity'],10)
    def test_unknown(self):
        with self.assertRaises(ValueError): inspect_term(self.dst,99)
    def test_duplicate(self):
        self.sql("INSERT INTO slots(id,term_id,day,session,period,activity) VALUES(99,1,2,'Chiều',1,'Học ôn')")
        with self.assertRaises(ValueError): self.report()
    def test_grid(self):
        r=self.report(); self.assertEqual(len(r['sessions']),14); self.assertEqual(r['slot_count'],10); self.assertEqual(sum(s['active_count'] for s in r['sessions']),10)
