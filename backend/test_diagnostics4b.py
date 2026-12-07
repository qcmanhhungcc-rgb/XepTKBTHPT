import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from contextlib import closing
from fastapi import FastAPI, HTTPException
from activity404 import ActivityGate
from diagnostics4b import install

class DiagnosticsJobs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/'test.db'
        with closing(sqlite3.connect(self.path)) as c:
            c.execute('CREATE TABLE sample (id INTEGER)'); c.commit()
        self.entered = threading.Event(); self.release = threading.Event()
        self.m = SimpleNamespace(app=FastAPI(), activity_gate=ActivityGate(), db=lambda: closing(sqlite3.connect(self.path)), cancel_solvers=lambda: self.m.activity_gate.begin_shutdown())
        def fake(c,pid,**kw):
            self.entered.set()
            kw['progress'](dict(completed=1,test='baseline',status='INFEASIBLE'))
            self.release.wait(3)
            return {'state':'cancelled' if kw['stop'].is_set() else 'complete'}
        install(self.m,fake)
        self.routes = {r.endpoint.__name__:r.endpoint for r in self.m.app.routes if r.path.startswith('/api/diagnostics')}
    def tearDown(self):
        self.release.set(); self.m.activity_gate.wait_idle(); self.tmp.cleanup()
    def launch(self):
        jid=self.routes['start'](1,{'workers':1})['id']; self.assertTrue(self.entered.wait(2)); return jid
    def test_exclusion_and_stop(self):
        jid=self.launch()
        with self.assertRaises(HTTPException): self.m.activity_gate.start_solver()
        self.assertFalse(self.m.activity_gate.enter(True))
        self.assertTrue(self.routes['stop'](jid)['ok']); self.release.set(); self.m.activity_gate.wait_idle()
        self.assertEqual(self.routes['result'](jid)['phase'],'cancelled')
    def test_progress_and_stale(self):
        jid=self.launch()
        with closing(sqlite3.connect(self.path)) as c:
            c.execute('INSERT INTO sample VALUES (1)'); c.commit()
        self.release.set(); self.m.activity_gate.wait_idle()
        self.assertTrue(self.routes['result'](jid)['stale'])
        self.assertEqual(self.routes['status'](jid)['completed'],1)
    def test_invalid_and_missing(self):
        for data in ({'workers':0},{'class_ids':[]},{'base_run_id':'x'},{'budget':121}):
            with self.assertRaises(HTTPException): self.routes['start'](1,data)
        with self.assertRaises(HTTPException): self.routes['status']('missing')
        self.assertEqual(self.m.activity_gate.solvers,0)
    def test_shutdown(self):
        jid=self.launch(); self.m.cancel_solvers(); self.release.set(); self.m.activity_gate.wait_idle()
        self.assertEqual(self.routes['status'](jid)['phase'],'cancelled')

    def test_http_roundtrip(self):
        from fastapi.testclient import TestClient
        with TestClient(self.m.app) as client:
            response=client.post('/api/diagnostics/jobs/1',json={'workers':1})
            self.assertEqual(response.status_code,200,response.text)
            jid=response.json()['id']
            self.assertTrue(self.entered.wait(2))
            self.assertEqual(client.get('/api/diagnostics/jobs/result/'+jid).status_code,409)
            self.assertEqual(client.get('/api/diagnostics/jobs/status/'+jid).json()['phase'],'running')
            self.release.set(); self.m.activity_gate.wait_idle()
            response=client.get('/api/diagnostics/jobs/result/'+jid)
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json(),{'report':{'state':'complete'},'stale':False,'phase':'done'})
