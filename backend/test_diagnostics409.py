import tempfile
import unittest
from pathlib import Path
from database import connection
from migrations import REQUIRED
from activity404 import ActivityGate
from diagnostics409 import report, configure_events, log
from backup403 import snapshot

class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'private-name.sqlite3'
        self.gate = ActivityGate()
        with connection(self.path) as c:
            for table, cols in REQUIRED.items():
                c.execute(f'CREATE TABLE "{table}" ('+', '.join('"'+x+'"' for x in cols)+')')
            c.commit()

    def report(self): return report(self.path, self.gate, 'test')

    def test_read_only_private(self):
        before = self.path.read_bytes()
        r = self.report()
        self.assertEqual(r['database']['status'], 'ok')
        self.assertNotIn('private-name', str(r))
        self.assertEqual(before, self.path.read_bytes())

    def test_activity(self):
        self.gate.start_solver()
        self.assertTrue(self.report()['activity']['solver_running'])
        self.gate.finish_solver()
        self.assertFalse(self.report()['activity']['solver_running'])

    def test_backup(self):
        self.assertEqual(self.report()['backup']['status'], 'missing')
        snapshot(self.path, self.path.parent/'backups'/'private.sqlite3')
        self.assertEqual(self.report()['backup']['status'], 'ok')
        (self.path.parent/'backups'/'private.sqlite3').write_bytes(b'bad')
        self.assertEqual(self.report()['backup']['status'], 'error')

    def test_future_schema(self):
        with connection(self.path) as c: c.execute('PRAGMA user_version=99')
        self.assertEqual(self.report()['database']['status'], 'error')

    def test_rotation(self):
        configure_events(self.path.parent)
        try:
            log.handlers[0].maxBytes = 100
            for _ in range(20): log.info('backend_start')
            self.assertEqual(len(list(self.path.parent.glob('operations.log*'))), 4)
        finally:
            for h in list(log.handlers): log.removeHandler(h); h.close()

    def test_endpoint(self):
        from types import SimpleNamespace
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from diagnostics409 import install
        m = SimpleNamespace(app=FastAPI(), DB=self.path, activity_gate=self.gate)
        install(m)
        r = TestClient(m.app).get('/api/system/diagnostics')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['database']['status'], 'ok')
