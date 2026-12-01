import tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
import main
from data_offline import copy
class ExtraTest(unittest.TestCase):
 def test_load_and_copy(self):
  old=main.DB
  try:
   with tempfile.TemporaryDirectory() as d:
    main.DB=Path(d)/'test.sqlite3';main.init();c=TestClient(main.app)
    def add(t,code,**kw):
     r=c.post('/api/'+t,json=dict(code=code,name=code,**kw));self.assertEqual(r.status_code,201,r.text);return r.json()['id']
    s=add('schools','S');y=add('years','Y',school_id=s);t=add('terms','T',year_id=y);p=add('projects','P',term_id=t);g=add('teachers','GV');sub=add('subjects','M');add('slots','S1',term_id=t,day=2,session='Sáng',period=1,activity='Chính khóa')
    for i in range(2):
     cl=add('classes','L'+str(i),grade=10,size=40,session='Sáng');pl=add('plans','P'+str(i),term_id=t,class_id=cl,subject_id=sub,activity='Chính khóa',periods=1,session='Sáng');add('assignments','A'+str(i),plan_id=pl,teacher_id=g,periods=1)
    r=c.get(f'/api/readiness/{p}').json();self.assertFalse(r['ready']);self.assertTrue(any('1/2 tiết' in x['message'] for x in r['issues']))
    dest=Path(d)/'central.sqlite3';copy(main.DB,dest);self.assertTrue(dest.exists());self.assertRaises(ValueError,copy,main.DB,dest);copy(main.DB,dest,True);self.assertEqual(len(list(Path(d).glob('before_restore*'))),1)
  finally: main.DB=old
