import unittest,sqlite3
from contextlib import closing
import test_database_schema_v2 as fixtures
from database_schema_v2 import migrate_copy
from flexible_repository11 import read_term,verify_legacy,recover_copy

class RepositoryTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.SchemaV2Tests('test_copy'); f.setUp(); self.addCleanup(f.doCleanups)
        self.src,self.dst=f.src,f.dst
        migrate_copy(self.src,self.dst)
    def test_read(self):
        before=self.dst.read_bytes(); self.assertEqual(read_term(self.dst,1)['totals']['teacher_periods'],6); self.assertEqual(before,self.dst.read_bytes())
    def test_unknown_term(self):
        with self.assertRaises(ValueError): read_term(self.dst,99)
    def test_verify(self): self.assertTrue(verify_legacy(self.src,self.dst))
    def test_recover(self):
        p=self.dst.with_suffix('.recovered'); recover_copy(self.src,self.dst,p); self.assertTrue(verify_legacy(p,self.dst))
    def test_no_overwrite(self):
        with self.assertRaises(ValueError): recover_copy(self.src,self.dst,self.src)
    def test_changed_legacy(self):
        with closing(sqlite3.connect(self.dst)) as c,c: c.execute('UPDATE assignments SET periods=99')
        with self.assertRaises(ValueError): verify_legacy(self.src,self.dst)
    def test_changed_units(self):
        with closing(sqlite3.connect(self.dst)) as c,c: c.execute('UPDATE flexible_units SET actual_periods=9')
        with self.assertRaises(ValueError): read_term(self.dst,1)
