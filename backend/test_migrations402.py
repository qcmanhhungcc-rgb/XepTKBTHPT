import tempfile
import unittest
from pathlib import Path
from database import connection
from migrations import audit, migrate, REQUIRED

class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'test.sqlite3'
        with connection(self.path) as c:
            for table,cols in REQUIRED.items():
                c.execute(f'CREATE TABLE "{table}" ('+', '.join('"'+x+'"' for x in cols)+')')
            c.commit()

    def test_audit_read_only(self):
        before=self.path.read_bytes()
        with connection(self.path) as c: self.assertFalse(audit(c)['errors'])
        self.assertEqual(before,self.path.read_bytes())

    def test_migrate_idempotent(self):
        result=migrate(self.path)
        self.assertTrue(result['changed'])
        with connection(result['backup']) as c: self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],0)
        self.assertFalse(migrate(self.path)['changed'])

    def test_missing_table(self):
        with connection(self.path) as c: c.execute('DROP TABLE teachers')
        with self.assertRaises(ValueError): migrate(self.path)
        self.assertFalse((self.path.parent/'backups').exists())

    def test_future_version(self):
        with connection(self.path) as c: c.execute('PRAGMA user_version=99')
        with self.assertRaises(ValueError): migrate(self.path)

    def test_invalid_history_and_group(self):
        with connection(self.path) as c:
            c.execute("INSERT INTO solver_runs(id,project_id,result) VALUES('test',99,'{}')")
            c.execute("INSERT INTO afternoon_groups(id,members) VALUES(1,'[99,99]')")
            c.commit()
            report=audit(c)
        self.assertEqual(len(report['warnings']),3)
        self.assertFalse(report['errors'])
