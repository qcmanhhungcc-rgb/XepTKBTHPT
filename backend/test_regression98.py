import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import main, backup97

class Regression98(unittest.TestCase):
 def test_fresh_database_and_restore(self):
  with tempfile.TemporaryDirectory() as d, patch.object(main,'DB',Path(d)/'test.sqlite3'):
   main.init()
   client=TestClient(main.app)
   self.assertEqual(client.get('/api/version').json()['version'],'1.0.0-alpha.5-final.2')
   with main.db() as c:
    self.assertEqual(c.execute('SELECT count(*) FROM afternoon_groups').fetchone()[0],0)
   self.assertEqual(client.post('/api/schools',json={'code':'A','name':'A'}).status_code,201)
   saved=Path(client.post('/api/data-backup').json()['path'])
   self.assertEqual(client.post('/api/schools',json={'code':'B','name':'B'}).status_code,201)
   self.assertEqual(client.post('/api/backup97/restore',json={'name':saved.name,'confirm':'PHUC HOI'}).status_code,200)
   self.assertEqual(len(client.get('/api/schools').json()),1)
   self.assertEqual(len(list(saved.parent.glob('*.sqlite3'))),2)
