import sqlite3
import tempfile
import unittest
import threading
from pathlib import Path
from contextlib import closing
from lifecycle408 import database_owner
from activity404 import ActivityGate
from fastapi import HTTPException

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'test.sqlite3'
        with closing(sqlite3.connect(self.path)) as c:
            c.execute('CREATE TABLE test (id INTEGER)'); c.commit()
        self.marker = Path(str(self.path) + '.session')

    def test_exclusive(self):
        with database_owner(self.path):
            with self.assertRaises(RuntimeError):
                with database_owner(self.path): pass
        with database_owner(self.path): pass

    def test_clean_exit(self):
        with database_owner(self.path): self.assertTrue(self.marker.exists())
        self.assertFalse(self.marker.exists())

    def test_interrupted_session(self):
        with self.assertRaises(ValueError):
            with database_owner(self.path): raise ValueError('test')
        self.assertTrue(self.marker.exists())
        with database_owner(self.path): pass
        self.assertFalse(self.marker.exists())

    def test_corrupt_database(self):
        self.path.write_bytes(b'not sqlite')
        with self.assertRaises((sqlite3.DatabaseError, RuntimeError)):
            with database_owner(self.path): pass
        self.assertEqual(self.path.read_bytes(), b'not sqlite')

    def test_shutdown_gate(self):
        gate = ActivityGate(); gate.start_solver(); gate.begin_shutdown()
        self.assertFalse(gate.enter())
        with self.assertRaises(HTTPException): gate.start_solver()
        done = threading.Event()
        t = threading.Thread(target=lambda: (gate.wait_idle(), done.set()), daemon=True)
        t.start()
        self.assertFalse(done.wait(.05))
        gate.finish_solver()
        self.assertTrue(done.wait(2)); t.join()

    def test_shutdown_cancels_direct_solver(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from fastapi import FastAPI
        import solver60
        m = SimpleNamespace(app=FastAPI(), activity_gate=ActivityGate())
        solver60.install(m)
        endpoint = next(r.endpoint for r in m.app.routes if getattr(r, 'path', '') == '/api/solver/run/{pid}')
        started = threading.Event(); results = []
        def execute(*args, job=None, **kwargs):
            started.set()
            return {'status': 'CANCELLED' if job['stop'].wait(2) else 'TIMEOUT'}
        with patch.object(solver60, 'execute_snapshot', side_effect=execute):
            t = threading.Thread(target=lambda: results.append(endpoint(1, {'seconds': 1})))
            t.start()
            try:
                self.assertTrue(started.wait(2)); m.cancel_solvers()
            finally:
                t.join(3)
        self.assertEqual(results, [{'status': 'CANCELLED'}])
        self.assertEqual(m.activity_gate.solvers, 0)
