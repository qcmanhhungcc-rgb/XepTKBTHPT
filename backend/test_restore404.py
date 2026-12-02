import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import main
import backup97
import solver60
from activity404 import ActivityGate


class RestoreTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        p = patch.object(main, 'DB', Path(temp.name)/'test.sqlite3')
        p.start(); self.addCleanup(p.stop)
        main.init()
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)
        self.client.post('/api/schools', json={'code':'A','name':'A'})
        self.saved = Path(self.client.post('/api/data-backup').json()['path'])
        self.client.post('/api/schools', json={'code':'B','name':'B'})

    def restore(self):
        return self.client.post('/api/backup97/restore', json={'name':self.saved.name,'confirm':'PHUC HOI'})

    def count(self):
        return len(self.client.get('/api/schools').json())

    def test_success(self):
        r = self.restore()
        self.assertEqual(r.status_code,200)
        self.assertEqual(self.count(),1)
        self.assertTrue((self.saved.parent/r.json()['safety_backup']).exists())
        self.assertTrue(any(x['action']=='Phục hồi thành công' for x in self.client.get('/api/data93/info').json()['log']))

    def test_publish_failure(self):
        with patch('backup403.os.replace',side_effect=OSError('simulated')):
            self.assertEqual(self.restore().status_code,422)
        self.assertEqual(self.count(),2)
        self.assertEqual(len(list(self.saved.parent.glob('before_restore_*'))),1)
        self.assertEqual(self.restore().status_code,200)

    def test_invalid_backup(self):
        self.saved.write_bytes(b'invalid')
        self.assertEqual(self.restore().status_code,422)
        self.assertEqual(self.count(),2)

    def test_background_solver(self):
        started, release = threading.Event(), threading.Event()
        def solve(*args,**kwargs):
            started.set(); release.wait(5); return {'status':'TEST'}
        with patch.object(solver60,'solve',side_effect=solve):
            r=self.client.post('/api/solver/jobs/1',json={'seconds':1,'workers':1})
            self.assertEqual(r.status_code,200)
            try:
                self.assertTrue(started.wait(2))
                self.assertEqual(self.restore().status_code,409)
            finally:
                release.set()
                deadline=time.monotonic()+5
                while main.activity_gate.solvers and time.monotonic()<deadline: time.sleep(.01)
            self.assertEqual(main.activity_gate.solvers,0)
        self.assertEqual(self.restore().status_code,200)

    def test_thread_start_failure(self):
        with patch.object(solver60.threading.Thread,'start',side_effect=RuntimeError('simulated')):
            # Direct endpoint avoids patching TestClient's own worker thread.
            endpoint=next(r.endpoint for r in main.app.routes if getattr(r,'path','')=='/api/solver/jobs/{pid}')
            with self.assertRaises(RuntimeError): endpoint(1,{'seconds':1,'workers':1})
        self.assertEqual(main.activity_gate.solvers,0)
        self.assertEqual(self.restore().status_code,200)

    def test_gate(self):
        g=ActivityGate()
        self.assertTrue(g.enter()); self.assertFalse(g.enter(True)); g.leave()
        self.assertTrue(g.enter(True)); self.assertFalse(g.enter()); self.assertFalse(g.enter(True))
        g.leave(True); self.assertTrue(g.enter()); g.leave()
