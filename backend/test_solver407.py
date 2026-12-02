import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import HTTPException
from database import transaction
from activity404 import ActivityGate
from solver60 import execute_snapshot


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'test.sqlite'
        self.m = SimpleNamespace(db=lambda: transaction(self.path))
        with self.m.db() as c:
            c.execute('CREATE TABLE source (value INTEGER)')
            c.execute('INSERT INTO source VALUES (1)')

    def result(self):
        return {'run_id': 'r1', 'status': 'FEASIBLE', 'rows': []}

    def history(self):
        with self.m.db() as c:
            if not c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone():
                return 0
            return c.execute('SELECT count(*) FROM solver_runs').fetchone()[0]

    def test_publish(self):
        with patch('solver60.solve', return_value=self.result()):
            self.assertEqual(execute_snapshot(self.m, 1, 1)['run_id'], 'r1')
        self.assertEqual(self.history(), 1)

    def test_concurrent_write_rejects_stale_result(self):
        def solve(c, *args):
            with self.m.db() as live:
                live.execute('UPDATE source SET value=2')
            self.assertEqual(c.execute('SELECT value FROM source').fetchone()[0], 1)
            return self.result()
        with patch('solver60.solve', side_effect=solve):
            with self.assertRaises(HTTPException) as error:
                execute_snapshot(self.m, 1, 1)
        self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(self.history(), 0)

    def test_cancel_feasible(self):
        job = {'stop': threading.Event(), 'publish_lock': threading.Lock()}
        def solve(*args):
            job['stop'].set()
            return self.result()
        with patch('solver60.solve', side_effect=solve):
            self.assertEqual(execute_snapshot(self.m, 1, 1, job=job)['status'], 'CANCELLED')
        self.assertEqual(self.history(), 0)

    def test_failed_publish_rolls_back(self):
        with self.m.db() as c:
            c.execute('CREATE TABLE solver_runs (id TEXT PRIMARY KEY, project_id INTEGER, created TEXT, result TEXT)')
            c.execute("CREATE TRIGGER reject_run BEFORE INSERT ON solver_runs BEGIN SELECT RAISE(ABORT, 'test'); END")
        with patch('solver60.solve', return_value=self.result()):
            with self.assertRaises(sqlite3.IntegrityError):
                execute_snapshot(self.m, 1, 1)
        self.assertEqual(self.history(), 0)

    def test_exclusive_gate(self):
        gate = ActivityGate()
        gate.start_solver()
        with self.assertRaises(HTTPException):
            gate.start_solver()
        self.assertFalse(gate.enter(restore=True))
        gate.finish_solver()
        self.assertTrue(gate.enter(restore=True))
        gate.leave(restore=True)

    def test_keep_feasible(self):
        job = {'stop': threading.Event(), 'publish_lock': threading.Lock(), 'keep_result': True}
        def solve(*args):
            job['stop'].set()
            return self.result()
        with patch('solver60.solve', side_effect=solve):
            result = execute_snapshot(self.m, 1, 1, job=job)
        self.assertTrue(result['performance']['ended_early'])
        self.assertEqual(self.history(), 1)

    def test_keep_without_solution(self):
        job = {'stop': threading.Event(), 'publish_lock': threading.Lock(), 'keep_result': True}
        def solve(*args):
            job['stop'].set()
            return {'status': 'UNKNOWN', 'rows': []}
        with patch('solver60.solve', side_effect=solve):
            self.assertEqual(execute_snapshot(self.m, 1, 1, job=job)['status'], 'CANCELLED')
        self.assertEqual(self.history(), 0)

    def test_keep_stale_result(self):
        job = {'stop': threading.Event(), 'publish_lock': threading.Lock(), 'keep_result': True}
        def solve(*args):
            job['stop'].set()
            with self.m.db() as live:
                live.execute('UPDATE source SET value=2')
            return self.result()
        with patch('solver60.solve', side_effect=solve):
            with self.assertRaises(HTTPException):
                execute_snapshot(self.m, 1, 1, job=job)
        self.assertEqual(self.history(), 0)
