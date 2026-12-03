"""Portable process-level regression tests using disposable databases only."""
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from database import transaction
from lifecycle408 import database_owner


class StabilityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name) / 'Dữ liệu thử nghiệm # 1'
        folder.mkdir()
        self.db = folder / 'Thời khóa biểu.sqlite3'
        with transaction(self.db) as c:
            c.execute('CREATE TABLE sample (name TEXT)')
            c.execute('INSERT INTO sample VALUES (?)', ('Tiếng Việt',))

    def child(self, code):
        return subprocess.run([sys.executable, '-c', code, str(self.db)],
                              cwd=Path(__file__).resolve().parent,
                              capture_output=True, timeout=20)

    def test_unicode_path_and_readonly_uri(self):
        with database_owner(self.db):
            with closing(sqlite3.connect(self.db.as_uri()+'?mode=ro', uri=True)) as c:
                self.assertEqual(c.execute('SELECT name FROM sample').fetchone()[0], 'Tiếng Việt')

    def test_exclusive_across_processes(self):
        code = '''import sys
from lifecycle408 import database_owner
try:
    with database_owner(sys.argv[1]): pass
except RuntimeError:
    sys.exit(17)
'''
        with database_owner(self.db):
            result = self.child(code)
            self.assertEqual(result.returncode, 17, result.stderr)
        self.assertEqual(self.child(code).returncode, 0)

    def test_abrupt_exit_rolls_back_and_releases_owner(self):
        result = self.child('''import os, sys, sqlite3
from lifecycle408 import database_owner
with database_owner(sys.argv[1]):
    c = sqlite3.connect(sys.argv[1])
    c.execute('INSERT INTO sample VALUES (?)', ('uncommitted',))
    os._exit(23)
''')
        self.assertEqual(result.returncode, 23, result.stderr)
        marker = Path(str(self.db)+'.session')
        self.assertTrue(marker.exists())
        # SQLite may need writable recovery of a hot rollback journal before
        # the launcher's read-only integrity check. Do not modify production data.
        with closing(sqlite3.connect(self.db)) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM sample').fetchone()[0], 1)
        with database_owner(self.db):
            self.assertTrue(marker.exists())
        self.assertFalse(marker.exists())

    def test_backup_with_unicode_path(self):
        target = self.db.parent / 'Bản sao # 2.sqlite3'
        with closing(sqlite3.connect(self.db.as_uri()+'?mode=ro', uri=True)) as src:
            with closing(sqlite3.connect(target)) as dst:
                src.backup(dst)
                self.assertEqual(dst.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
                self.assertEqual(dst.execute('SELECT name FROM sample').fetchone()[0], 'Tiếng Việt')
        with transaction(target) as c:
            c.execute('DELETE FROM sample')
        with transaction(self.db) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM sample').fetchone()[0], 1)
