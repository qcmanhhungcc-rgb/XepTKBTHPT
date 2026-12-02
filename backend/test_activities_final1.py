import unittest
import test_alpha5_final as base
from export80 import build
from export81 import generate
from openpyxl import load_workbook

class ActivityTests(unittest.TestCase):
 setUp=base.ComparisonIntegrationTests.setUp
 add=base.ComparisonIntegrationTests.add
 def prepare(self):
  with __import__('main').db() as c:
   cl,=c.execute('SELECT id FROM classes').fetchone(); term,=c.execute('SELECT term_id FROM projects WHERE id=?',(self.pid,)).fetchone()
  dest=self.add('classes','10A2',grade=10,size=40,session='Cả hai')
  slot=self.add('slots','C1',term_id=term,day=2,session='Chiều',period=1)
  act=self.add('activities','Lao động',color='#AABBCC')
  self.add('class_activities','HD',project_id=self.pid,class_id=cl,activity_id=act,slot_id=slot)
  return cl,dest
 def bulk(self,action,ids,**kw):
  return self.client.post(f'/api/activity-bulk/{self.pid}',json=dict(action=action,ids=ids,confirm=True,**kw))
 def test_copy_delete(self):
  cl,dest=self.prepare()
  self.assertEqual(self.bulk('copy',[dest],source=cl).json()['count'],1)
  self.assertEqual(self.bulk('copy',[dest],source=cl).json()['skipped'],1)
  self.assertEqual(self.bulk('delete',[dest]).json()['count'],1)
  with __import__('main').db() as c:
   self.assertEqual(c.execute('SELECT count(*) FROM class_activities').fetchone()[0],1)
 def test_invalid_atomic(self):
  cl,dest=self.prepare()
  self.assertEqual(self.bulk('copy',[dest,99999],source=cl).status_code,422)
  with __import__('main').db() as c:
   self.assertEqual(c.execute('SELECT count(*) FROM class_activities').fetchone()[0],1)
 def test_export(self):
  cl,dest=self.prepare()
  self.bulk('copy',[dest],source=cl)
  with __import__('main').db() as c:
   data=build(c,self.pid,'a')
   self.assertIn('Lao động',str(data['tables']))
   self.assertNotIn('Lao động',str(build(c,self.pid,'a',layout='vnedu')['tables']))
   out=generate(c,self.pid,'a',{'lop_c'})
   w=load_workbook(out)
   self.assertTrue(any(cell.value=='Lao động' for sheet in w for row in sheet for cell in row))

 def test_selected_copy(self):
  cl,dest=self.prepare()
  with __import__('main').db() as c:
   first=dict(c.execute('SELECT * FROM class_activities').fetchone())
   term=c.execute('SELECT term_id FROM projects WHERE id=?',(self.pid,)).fetchone()[0]
  slot=self.add('slots','C2',term_id=term,day=2,session='Chiều',period=2)
  second=self.add('class_activities','HD2',project_id=self.pid,class_id=cl,activity_id=first['activity_id'],slot_id=slot)
  self.assertEqual(self.bulk('copy',[dest],source=cl,activity_ids=[second]).json()['count'],1)
  with __import__('main').db() as c:
   self.assertEqual([r[0] for r in c.execute('SELECT slot_id FROM class_activities WHERE class_id=?',(dest,))],[slot])
 def test_invalid_selection(self):
  cl,dest=self.prepare()
  for selection in ([],[99999],None,[True]):
   self.assertEqual(self.bulk('copy',[dest],source=cl,activity_ids=selection).status_code,422)
  with __import__('main').db() as c:
   self.assertEqual(c.execute('SELECT count(*) FROM class_activities').fetchone()[0],1)
