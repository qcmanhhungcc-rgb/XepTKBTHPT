import unittest, tempfile, io
from pathlib import Path
from fastapi.testclient import TestClient
from openpyxl import load_workbook, Workbook
import main
class VietnameseTest(unittest.TestCase):
 def test_all_templates(self):
  with tempfile.TemporaryDirectory() as d:
   main.DB=Path(d)/'test.sqlite3';main.init();c=TestClient(main.app)
   for t,(title,fs) in main.SCHEMA.items():
    r=c.get('/api/'+t+'/export?template=true');self.assertEqual(r.status_code,200)
    w=load_workbook(io.BytesIO(r.content));self.assertEqual(w.active.title,title);self.assertEqual(list(next(w.active.values)),list(main.excel_labels(t).values()));self.assertIn('Hướng dẫn',w.sheetnames)
    self.assertEqual(c.post('/api/'+t+'/import',files={'file':('m.xlsx',r.content)}).json()['count'],0)
   c.post('/api/departments',json={'code':'001','name':'Toán Tin'})
   w=Workbook();w.active.append(['Mã GV','Họ tên','Mã tổ chuyên môn']);w.active.append(['GV1','Giáo viên thử','001']);b=io.BytesIO();w.save(b)
   r=c.post('/api/teachers/import',files={'file':('m.xlsx',b.getvalue())});self.assertEqual(r.status_code,200,r.text)
   w=load_workbook(io.BytesIO(c.get('/api/teachers/export').content));self.assertEqual(w.active.cell(2,list(main.excel_labels('teachers')).index('department_id')+1).value,'001')
   w.active['A2']='GV2';b=io.BytesIO();w.save(b);self.assertEqual(c.post('/api/advanced/import',data={'table':'teachers','mapping':'{}'},files={'file':('m.xlsx',b.getvalue())}).status_code,200)
