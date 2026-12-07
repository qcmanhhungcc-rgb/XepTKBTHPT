import unittest, sqlite3
from contextlib import closing
import test_flexible_groups11 as fixtures
from flexible_validation11 import inspect_database

class ValidationTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.GroupTests('test_original'); f.setUp(); self.addCleanup(f.doCleanups); self.dst=f.dst
    def change(self,sql):
        with closing(sqlite3.connect(self.dst)) as c,c: c.executescript(sql)
    def test_valid(self):
        r=inspect_database(self.dst); self.assertTrue(r['ready'],r); self.assertEqual(r['terms'][0]['totals']['teacher_periods'],12)
    def test_readonly(self):
        b=self.dst.read_bytes(); inspect_database(self.dst); self.assertEqual(b,self.dst.read_bytes())
    def test_wrong_version(self):
        self.change('PRAGMA user_version=1'); self.assertFalse(inspect_database(self.dst)['ready'])
    def test_plan_block(self):
        self.change('UPDATE flexible_plans SET block_length=1'); self.assertFalse(inspect_database(self.dst)['ready'])
    def test_unit_policy(self):
        self.change('UPDATE flexible_units SET legacy_c123=0'); self.assertFalse(inspect_database(self.dst)['ready'])
    def test_shortage(self):
        self.change('DELETE FROM slots'); r=inspect_database(self.dst); self.assertFalse(r['ready']); self.assertTrue(r['terms'][0]['structural_shortages'])
    def test_conservation(self):
        self.change('UPDATE flexible_assignments SET actual_periods=0'); self.assertFalse(inspect_database(self.dst)['ready'])
    def test_marker(self):
        self.change("UPDATE flexible_metadata SET value='bad' WHERE key='legacy_schema'"); self.assertFalse(inspect_database(self.dst)['ready'])
