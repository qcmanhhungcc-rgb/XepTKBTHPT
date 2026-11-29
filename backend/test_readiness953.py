import unittest, tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import main
class Readiness953(unittest.TestCase):
 def test_flexible_and_fixed(self):
  old=main.DB
  try:
   with tempfile.TemporaryDirectory() as d:
    main.DB=Path(d)/'test.sqlite3';main.init();c=TestClient(main.app)
    def add(t,code,**kw):
     r=c.post('/api/'+t,json=dict(code=code,name=code,**kw));self.assertEqual(r.status_code,201,r.text);return r.json()['id']
    sc=add('schools','S');y=add('years','Y',school_id=sc);t=add('terms','T',year_id=y);p=add('projects','P',term_id=t);g=add('teachers','GV');sub=add('subjects','M');cl=add('classes','L',grade=12,size=40,session='Cả hai')
    s=add('slots','S1',term_id=t,day=2,session='Sáng',period=1,activity='Chính khóa');[add('slots','C'+str(n),term_id=t,day=2,session='Chiều',period=n,activity='Linh hoạt') for n in (1,2,3)]
    for i,(activity,session) in enumerate([('Chính khóa','Sáng'),('Học ôn','Chiều')]):
     pl=add('plans','P'+str(i),term_id=t,class_id=cl,subject_id=sub,activity=activity,periods=1,session=session);a=add('assignments','A'+str(i),plan_id=pl,teacher_id=g,periods=1)
     if i==0:add('fixed_lessons','F',project_id=p,assignment_id=a,slot_id=s)
    r=c.get(f'/api/readiness/{p}').json();self.assertTrue(r['ready'],r)
  finally:main.DB=old
