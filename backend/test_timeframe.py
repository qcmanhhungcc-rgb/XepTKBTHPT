import unittest,tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import main
class TimeframeTest(unittest.TestCase):
 def test_preserve(self):
  with tempfile.TemporaryDirectory() as d:
   main.DB=Path(d)/'test.sqlite3';main.init();c=TestClient(main.app)
   def add(t,code,**kw):
    r=c.post('/api/'+t,json=dict(code=code,name=code,**kw));self.assertEqual(r.status_code,201,r.text);return r.json()['id']
   school=add('schools','S');year=add('years','Y',school_id=school);term=add('terms','T',year_id=year);project=add('projects','P',term_id=term);teacher=add('teachers','GV');slot=add('slots','namhoc',term_id=term,day=2,session='Sáng',period=1,activity='Chính khóa');rule=add('teacher_rules','R',project_id=project,target_id=teacher,slot_id=slot,kind='Bắt buộc dạy')
   r=c.post('/api/timeframe',json=dict(term_id=term,fill=True,normalize=True));self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()['added'],69);self.assertTrue(Path(r.json()['backup']).exists());self.assertEqual(len(c.get('/api/slots').json()),70);self.assertEqual(next(x for x in c.get('/api/slots').json() if x['id']==slot)['name'],'Thứ 2 sáng tiết 1');self.assertEqual(c.get('/api/teacher_rules').json()[0]['slot_id'],slot)
   r=c.post('/api/timeframe',json=dict(term_id=term,changes=[dict(day=2,session='Sáng',period=1,activity='Không sử dụng')]));self.assertEqual(r.status_code,409);self.assertEqual(c.get('/api/data-info').json()['foreign_key_errors'],0);self.assertEqual(c.post('/api/timeframe',json=dict(term_id=term,fill=True)).json()['added'],0)
