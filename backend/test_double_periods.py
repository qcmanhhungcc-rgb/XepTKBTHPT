import unittest,tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import main
class NewRulesTest(unittest.TestCase):
 def test_new_rules(self):
  with tempfile.TemporaryDirectory() as d:
   main.DB=Path(d)/'test.sqlite3';main.init();c=TestClient(main.app)
   def add(t,code,**kw):
    r=c.post('/api/'+t,json=dict(code=code,name=code,**kw));self.assertEqual(r.status_code,201,r.text);return r.json()['id']
   school=add('schools','S');year=add('years','Y',school_id=school);term=add('terms','T',year_id=year);project=add('projects','P',term_id=term);sub=add('subjects','Toan');teacher=add('teachers','GV');cls=add('classes','10A1',grade=10,size=40,session='Sáng');plan=add('plans','KH',term_id=term,class_id=cls,subject_id=sub,activity='Chính khóa',periods=4,session='Sáng');add('assignments','PC',plan_id=plan,teacher_id=teacher,periods=4)
   slots=[add('slots',f'S{i}',term_id=term,day=2,session='Sáng',period=i) for i in range(1,5)]
   mode=next(x for x in c.get('/api/operation_modes').json() if x['code']=='MUST_TEACH')
   self.assertEqual(c.put(f'/api/rule-matrix/{project}/teachers/{teacher}',json={'changes':[{'slot_id':s,'mode_id':mode['id']} for s in slots]}).status_code,200)
   self.assertEqual(c.put(f'/api/rule-matrix/{project}/classes/{cls}',json={'changes':[{'slot_id':slots[0],'state':'must_teach'}]}).status_code,422)
   add('double_period_rules','DK',project_id=project,subject_id=sub,pairs=2,enabled=1)
   self.assertTrue(c.get(f'/api/readiness/{project}').json()['ready'])
   add('class_rules','R',project_id=project,target_id=cls,slot_id=slots[1],kind='Cấm tiết')
   self.assertFalse(c.get(f'/api/readiness/{project}').json()['ready'])
   main.init();self.assertEqual(len(c.get('/api/double_period_rules').json()),1)
