import unittest,tempfile,io
from pathlib import Path
from fastapi.testclient import TestClient
from openpyxl import Workbook
import main
class TestAPI(unittest.TestCase):
 def test_workflow(self):
  with tempfile.TemporaryDirectory() as d:
   main.DB=Path(d)/'test.sqlite3';main.init();c=TestClient(main.app)
   def add(t,**data):
    r=c.post('/api/'+t,json=data);self.assertEqual(r.status_code,201,r.text);return r.json()['id']
   school=add('schools',code='CC',name='Trường thử nghiệm');year=add('years',code='26',name='2026–2027',school_id=school);term=add('terms',code='HK1',name='Học kỳ I',year_id=year)
   add('slots',code='T2S1',name='Thứ 2',term_id=term,day=2,session='Sáng',period=1);add('projects',code='P1',name='TKB 1',term_id=term)
   dep=add('departments',code='TT',name='Toán Tin');sub=add('subjects',code='TIN',name='Tin học');gv=add('teachers',code='GV1',name='GV thử',department_id=dep,subject_id=sub);add('classes',code='10A1',name='10A1',grade=10,size=40,teacher_id=gv,session='Sáng');add('rooms',code='P1',name='Phòng Tin',kind='Thực hành',capacity=40)
   self.assertEqual(c.delete(f'/api/teachers/{gv}').status_code,422)
   self.assertEqual(c.put(f'/api/teachers/{gv}',json={'code':'GV1','name':'GV sửa'}).status_code,200)
   self.assertEqual(c.get('/api/teachers').json()[0]['name'],'GV sửa')
   self.assertEqual(c.get('/api/subjects/export').status_code,200)
   w=Workbook();w.active.append(['code','name','short_name','vnedu','color']);w.active.append(['VAN','Văn',None,None,None]);w.active.append(['TIN','Trùng',None,None,None]);b=io.BytesIO();w.save(b)
   self.assertEqual(c.post('/api/subjects/import',files={'file':('a.xlsx',b.getvalue())}).status_code,409);self.assertEqual(len(c.get('/api/subjects').json()),1)
   w.active.delete_rows(3);b=io.BytesIO();w.save(b);self.assertEqual(c.post('/api/subjects/import',files={'file':('a.xlsx',b.getvalue())}).json()['count'],1)
if __name__=='__main__': unittest.main()
