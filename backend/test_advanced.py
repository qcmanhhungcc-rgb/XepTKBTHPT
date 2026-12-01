import unittest,tempfile,io,json
from pathlib import Path
from fastapi.testclient import TestClient
from openpyxl import Workbook
import main
class AdvancedTest(unittest.TestCase):
 def test_all(self):
  with tempfile.TemporaryDirectory() as d:
   main.DB=Path(d)/'test.sqlite3';main.init();c=TestClient(main.app)
   def add(t,**data):
    r=c.post('/api/'+t,json=data);self.assertEqual(r.status_code,201,r.text);return r.json()['id']
   def post(t,data,status=200):
    r=c.post('/api/advanced/'+t,json=data);self.assertEqual(r.status_code,status,r.text);return r.json()
   s=add('schools',code='S',name='S',level='THPT');y=add('years',code='Y',name='Y',school_id=s);t=add('terms',code='T',name='T',year_id=y);sub=add('subjects',code='TIN',name='Tin');gv=add('teachers',code='G',name='G')
   post('classes',dict(grade=10,names='10A1,10A2',size=40,session='Cả hai'));cl=c.get('/api/classes').json()[0]['id']
   post('classes',dict(grade=10,names='10A3,10A1',size=40,session='Cả hai'),409);self.assertEqual(len(c.get('/api/classes').json()),2)
   p=dict(mode='plans',term_id=t,activity='Chính khóa',session='Sáng',cells=[dict(class_id=cl,subject_id=sub,periods=3)]);post('matrix',p);pid=c.get('/api/plans').json()[0]['id'];a=dict(mode='assignments',cells=[dict(plan_id=pid,teacher_id=gv,periods=3)]);post('matrix',a);a['cells'][0]['periods']=4;post('matrix',a);self.assertEqual(c.get('/api/assignments').json()[0]['periods'],4)
   p['cells'][0]['periods']=0;post('matrix',p);self.assertEqual(c.get('/api/plans').json()[0]['periods'],0);self.assertEqual(c.get('/api/assignments').json()[0]['periods'],4)
   p['cells'][0]['periods']=1;post('matrix',p);a['cells'][0]['periods']=2;post('matrix',a);self.assertEqual(c.get('/api/assignments').json()[0]['periods'],2)
   project=add('projects',code='P',name='P',term_id=t)
   self.assertFalse(c.get('/api/readiness/'+str(project)).json()['ready'])
   import solver60
   from fastapi import HTTPException
   with main.db() as db:
    with self.assertRaises(HTTPException) as e: solver60.solve(db,project,1)
    self.assertIn('Chưa có phân công hoặc khung thời gian',e.exception.detail)
    from afternoon955 import effective_rows
    rows=[dict(r) for r in db.execute('SELECT * FROM assignments')]
    self.assertEqual(effective_rows(db,t,rows)[0]['periods'],1)
   p['cells'][0]['periods']=4;post('matrix',p);self.assertEqual(c.get('/api/plans').json()[0]['periods'],4)
   p['session']='Chiều';p['cells'][0]['periods']=3;post('matrix',p);p['cells'][0]['periods']=0;post('matrix',p);self.assertEqual(len(c.get('/api/plans').json()),1)
   co=add('combinations',code='C',name='C');add('combination_subjects',code='CS',name='CS',combination_id=co,subject_id=sub);add('class_combinations',code='CC',name='CC',class_id=cl,combination_id=co);g=add('groups',code='GR',name='GR',term_id=t,subject_id=sub);add('group_members',code='GM',name='GM',group_id=g,class_id=cl)
   w=Workbook();w.active.append(['Mã','Tên','Môn']);w.active.append(['G2','GV2','TIN']);b=io.BytesIO();w.save(b);r=c.post('/api/advanced/import',data={'table':'teachers','mapping':json.dumps({'code':'Mã','name':'Tên','subject_id':'Môn'})},files={'file':('a.xlsx',b.getvalue())});self.assertEqual(r.status_code,200,r.text);self.assertEqual(c.get('/api/version').json()['version'],main.app.version);main.init();self.assertEqual(len(c.get('/api/plans').json()),1)
