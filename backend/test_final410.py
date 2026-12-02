import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from security410 import LocalBoundary
from lifecycle408 import database_owner


class FinalTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        @app.post('/write')
        def write(): return {'ok': True}
        app.add_middleware(LocalBoundary, port=8766)
        self.client = TestClient(app, base_url='http://127.0.0.1:8766')

    def test_local(self):
        self.assertEqual(self.client.post('/write').status_code, 200)

    def test_same_origin(self):
        self.assertEqual(self.client.post('/write', headers={'Origin':'http://127.0.0.1:8766'}).status_code, 200)

    def test_foreign_origin(self):
        self.assertEqual(self.client.post('/write', headers={'Origin':'https://example.org'}).status_code, 403)

    def test_null_origin(self):
        self.assertEqual(self.client.post('/write', headers={'Origin':'null'}).status_code, 403)

    def test_rebinding_host(self):
        self.assertEqual(self.client.post('/write', headers={'Host':'example.org:8766'}).status_code, 403)

    def test_cross_site(self):
        self.assertEqual(self.client.post('/write', headers={'Sec-Fetch-Site':'cross-site'}).status_code, 403)

    def test_process_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/'test.sqlite3'
            with sqlite3.connect(db) as c: c.execute('CREATE TABLE t(id)')
            c.close()
            code = 'from lifecycle408 import database_owner; import sys\nwith database_owner(sys.argv[1]): pass'
            def child():
                return subprocess.run([sys.executable,'-c',code,str(db)], cwd=Path(__file__).parent, capture_output=True, timeout=15)
            with database_owner(db):
                self.assertNotEqual(child().returncode, 0)
            self.assertEqual(child().returncode, 0)

    def test_crash_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/'test.sqlite3'
            with sqlite3.connect(db) as c: c.execute('CREATE TABLE t(id)')
            c.close()
            code = 'from lifecycle408 import database_owner; import sys, os\nwith database_owner(sys.argv[1]): os._exit(7)'
            r = subprocess.run([sys.executable,'-c',code,str(db)], cwd=Path(__file__).parent, capture_output=True, timeout=15)
            self.assertEqual(r.returncode, 7)
            marker = Path(str(db)+'.session')
            self.assertTrue(marker.exists())
            with database_owner(db): pass
            self.assertFalse(marker.exists())
