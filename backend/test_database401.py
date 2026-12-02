import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from database import connection, transaction, BUSY_TIMEOUT_MS

class DatabaseTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name) / 'test.sqlite3'
        with transaction(self.path) as c:
            c.execute('CREATE TABLE parent(id INTEGER PRIMARY KEY)')
            c.execute('CREATE TABLE child(id INTEGER REFERENCES parent(id))')

    def test_commit_close_policy(self):
        with transaction(self.path) as c:
            self.assertEqual(c.execute('PRAGMA busy_timeout').fetchone()[0], BUSY_TIMEOUT_MS)
            self.assertEqual(c.execute('PRAGMA foreign_keys').fetchone()[0], 1)
            c.execute('INSERT INTO parent VALUES(1)')
        with self.assertRaises(sqlite3.ProgrammingError):
            c.execute('SELECT 1')
        with transaction(self.path) as c:
            self.assertEqual(c.execute('SELECT id FROM parent').fetchone()['id'], 1)

    def test_rollback(self):
        with self.assertRaises(ValueError):
            with transaction(self.path) as c:
                c.execute('INSERT INTO parent VALUES(1)')
                raise ValueError('failure')
        with transaction(self.path) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM parent').fetchone()[0], 0)

    def test_foreign_key(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with transaction(self.path) as c:
                c.execute('INSERT INTO parent VALUES(1)')
                c.execute('INSERT INTO child VALUES(2)')
        with transaction(self.path) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM parent').fetchone()[0], 0)

    def test_commit_failure(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with transaction(self.path) as c:
                c.execute('PRAGMA defer_foreign_keys=ON')
                c.execute('INSERT INTO child VALUES(2)')
        with self.assertRaises(sqlite3.ProgrammingError):
            c.execute('SELECT 1')
        with transaction(self.path) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM child').fetchone()[0], 0)

    def test_setup_failure_closes(self):
        c = sqlite3.connect(':memory:')
        class Failing:
            def execute(self, sql):
                raise RuntimeError('setup')
            def close(self):
                c.close()
        with patch('database.sqlite3.connect', return_value=Failing()):
            with self.assertRaises(RuntimeError):
                with connection(self.path, foreign_keys=True):
                    self.fail('must not yield')
        with self.assertRaises(sqlite3.ProgrammingError):
            c.execute('SELECT 1')

    def test_readonly(self):
        with connection(self.path.as_uri()+'?mode=ro', uri=True) as c:
            with self.assertRaises(sqlite3.OperationalError):
                c.execute('INSERT INTO parent VALUES(1)')

    def test_busy_timeout(self):
        with transaction(self.path) as c:
            c.execute('BEGIN IMMEDIATE')
            with connection(self.path, timeout_ms=20) as other:
                self.assertEqual(other.execute('PRAGMA busy_timeout').fetchone()[0], 20)
                with self.assertRaises(sqlite3.OperationalError):
                    other.execute('BEGIN IMMEDIATE')

    def test_interrupt_rolls_back(self):
        with self.assertRaises(KeyboardInterrupt):
            with transaction(self.path) as c:
                c.execute('INSERT INTO parent VALUES(1)')
                raise KeyboardInterrupt
        with transaction(self.path) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM parent').fetchone()[0], 0)
