import unittest,tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import main
class ConstraintsTest(unittest.TestCase):
 def test_rules(self):
  with tempfile.TemporaryDirectory() as d:
   main.DB=Path(d)/'test.sqlite3';main.init();c=TestClient(main.app)
   def add(t,code,**kw):
    r=c.post('/api/'+t,json=dict(code=code,name=code,**kw));self.assertEqual(r.status_code,201,r.text);return r.json()['id']
   school=add('schools','S');year=add('years','Y',school_id=school);term=add('terms','T',year_id=year);project=add('projects','P',term_id=term);slot=add('slots','S1',term_id=term,day=2,session='Sáng',period=1);sub=add('subjects','TIN');teacher=add('teachers','GV');cls=add('classes','10A1',grade=10,size=40,session='Sáng');plan=add('plans','KH',term_id=term,class_id=cls,subject_id=sub,activity='Chính khóa',periods=1,session='Sáng')
   self.assertFalse(c.get(f'/api/readiness/{project}').json()['ready'])
   a=add('assignments','PC',plan_id=plan,teacher_id=teacher,periods=1)
   self.assertTrue(c.get(f'/api/readiness/{project}').json()['ready'])
   add('fixed_lessons','F',project_id=project,assignment_id=a,slot_id=slot)
   rule=add('teacher_rules','R',project_id=project,target_id=teacher,slot_id=slot,kind='Cấm tiết')
   self.assertFalse(c.get(f'/api/readiness/{project}').json()['ready'])
   self.assertEqual(c.delete(f'/api/teacher_rules/{rule}').status_code,200)
   self.assertTrue(c.get(f'/api/readiness/{project}').json()['ready'])
   self.assertEqual(c.post('/api/fixed_lessons',json=dict(code='F2',name='F2',project_id=project,assignment_id=a,slot_id=slot)).status_code,422)

   url=f'/api/rule-matrix/{project}/teachers/{teacher}'
   def save(*changes): return c.put(url,json={'changes':list(changes)})
   self.assertEqual(save(dict(slot_id=slot,state='prefer',weight=70)).status_code,200)
   self.assertEqual(c.get('/api/teacher_rules').json()[0]['kind'],'Ưu tiên tiết')
   self.assertEqual(save(dict(slot_id=slot,state='blocked'),dict(slot_id=999,state='free')).status_code,422)
   self.assertEqual(c.get('/api/teacher_rules').json()[0]['kind'],'Ưu tiên tiết')
   self.assertEqual(save(dict(slot_id=slot,state='free')).status_code,200)
   self.assertEqual(c.get('/api/teacher_rules').json(),[])

   modes=c.get('/api/operation_modes').json();self.assertEqual(len(modes),8)
   custom=add('operation_modes','CUSTOM',symbol='N',color='#ff0000',behavior='Cấm tiết',scope='Giáo viên',sort_order=9)
   self.assertEqual(save(dict(slot_id=slot,mode_id=custom)).status_code,200)
   self.assertEqual(c.get('/api/teacher_rules').json()[0]['mode_id'],custom)
   self.assertEqual(c.delete('/api/operation_modes/'+str(custom)).status_code,409)
   self.assertEqual(c.delete('/api/operation_modes?confirm=true').status_code,409)
   self.assertEqual(len(c.get('/api/operation_modes').json()),9)
   self.assertEqual(c.delete('/api/teacher_rules').status_code,422)
   self.assertEqual(c.delete('/api/teacher_rules?confirm=true').json()['count'],1)
   self.assertEqual(c.delete('/api/operation_modes?confirm=true').json()['count'],9)
   main.init();self.assertEqual(len(c.get('/api/operation_modes').json()),1)
