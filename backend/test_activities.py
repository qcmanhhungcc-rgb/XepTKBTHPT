import unittest,tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import main
class ActivityTest(unittest.TestCase):
 def test_activity(self):
  with tempfile.TemporaryDirectory() as d:
   main.DB=Path(d)/'test.sqlite3';main.init();c=TestClient(main.app)
   def add(t,code,**kw):
    r=c.post('/api/'+t,json=dict(code=code,name=code,**kw));self.assertEqual(r.status_code,201,r.text);return r.json()['id']
   school=add('schools','S');year=add('years','Y',school_id=school);term=add('terms','T',year_id=year);project=add('projects','P',term_id=term);slot=add('slots','S1',term_id=term,day=2,session='Chiều',period=1);[add('slots','C'+str(n),term_id=term,day=2,session='Chiều',period=n) for n in (2,3)];sub=add('subjects','TIN');teacher=add('teachers','GV');cls=add('classes','10A1',grade=10,size=40,session='Cả hai');plan=add('plans','KH',term_id=term,class_id=cls,subject_id=sub,activity='Học ôn',periods=1,session='Chiều');a=add('assignments','PC',plan_id=plan,teacher_id=teacher,periods=1)
   self.assertTrue(c.get(f'/api/readiness/{project}').json()['ready'])
   activity=c.get('/api/activities').json()[0]['id'];event=dict(project_id=project,class_id=cls,slot_id=slot,activity_id=activity)
   e=add('class_activities','LD',**event)
   self.assertFalse(c.get(f'/api/readiness/{project}').json()['ready'])
   self.assertEqual(c.post('/api/class_activities',json=dict(code='LD2',name='LD2',**event)).status_code,409)
   self.assertEqual(c.post('/api/fixed_lessons',json=dict(code='F',name='F',project_id=project,assignment_id=a,slot_id=slot)).status_code,422)
   self.assertEqual(c.delete(f'/api/activities/{activity}').status_code,409)
   self.assertEqual(c.delete(f'/api/class_activities/{e}').status_code,200)
   add('fixed_lessons','F',project_id=project,assignment_id=a,slot_id=slot)
   self.assertEqual(c.post('/api/class_activities',json=dict(code='LD3',name='LD3',**event)).status_code,422)
