import io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from openpyxl import Workbook
import main

class BulkSafetyTest(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        p=patch.object(main,'DB',Path(d.name)/'test.sqlite3'); p.start(); self.addCleanup(p.stop)
        main.init(); self.client=TestClient(main.app); self.addCleanup(self.client.close)
        self.term=self.add('terms','T',year_id=self.add('years','Y',school_id=self.add('schools','S',level='THPT')))
        self.project=self.add('projects','P',term_id=self.term)
        self.cls=self.add('classes','10A1',grade=10,size=40,session='Cả hai')
        self.sub=self.add('subjects','TIN'); self.teacher=self.add('teachers','GV')
        self.plan=self.add('plans','KH',term_id=self.term,class_id=self.cls,subject_id=self.sub,activity='Chính khóa',session='Sáng',periods=3)
        self.slot=self.add('slots','S1',term_id=self.term,day=2,session='Sáng',period=1)
    def add(self,t,code,**kw):
        r=self.client.post('/api/'+t,json=dict(code=code,name=code,**kw)); self.assertEqual(r.status_code,201,r.text); return r.json()['id']
    def dump(self):
        with main.db() as c: return list(c.iterdump())
    def matrix(self,mode,cells,**kw):
        return self.client.post('/api/advanced/matrix',json=dict(mode=mode,cells=cells,term_id=self.term,activity='Chính khóa',session='Sáng',**kw))
    def excel(self,rows):
        w=Workbook(); self.addCleanup(w.close)
        for row in rows: w.active.append(row)
        b=io.BytesIO(); w.save(b); return {'file':('test.xlsx',b.getvalue())}
    def test_plan_rollback(self):
        before=self.dump(); r=self.matrix('plans',[dict(class_id=self.cls,subject_id=self.sub,periods=4),dict(class_id=self.cls,subject_id=99999,periods=5)])
        self.assertIn(r.status_code,(409,422)); self.assertEqual(before,self.dump())
    def test_assignment_scope_rollback(self):
        before=self.dump(); r=self.client.post('/api/advanced/matrix',json=dict(mode='assignments',term_id=self.term,activity='Chính khóa',session='Chiều',cells=[dict(plan_id=self.plan,teacher_id=self.teacher,periods=3)]))
        self.assertEqual(r.status_code,422); self.assertEqual(before,self.dump())
    def test_assignment_auto_plan_rollback(self):
        sub=self.add('subjects','VAN'); before=self.dump()
        r=self.matrix('assignments',[dict(class_id=self.cls,subject_id=sub,teacher_id=self.teacher,periods=2),dict(plan_id=self.plan,teacher_id=99999,periods=2)])
        self.assertEqual(r.status_code,422); self.assertEqual(before,self.dump())
    def test_rule_duplicate_rollback(self):
        before=self.dump(); r=self.client.put(f'/api/rule-matrix/{self.project}/teachers/{self.teacher}',json={'changes':[dict(slot_id=self.slot,state='blocked'),dict(slot_id=self.slot,state='free')]})
        self.assertEqual(r.status_code,422); self.assertEqual(before,self.dump())
    def test_advanced_excel_rollback(self):
        before=self.dump(); r=self.client.post('/api/advanced/import',data={'table':'subjects','mapping':'{}'},files=self.excel([['code','name'],['VAN','Van'],['TIN','Duplicate']]))
        self.assertEqual(r.status_code,422); self.assertEqual(before,self.dump())
    def test_teaching_preview_and_error_rollback(self):
        before=self.dump(); data={'term_id':self.term,'commit':'false'}
        r=self.client.post('/api/teaching/import',data=data,files=self.excel([['Họ tên giáo viên','Phân công học kỳ'],['GV','TIN: 10A1']]))
        self.assertEqual(r.status_code,200); self.assertFalse(r.json()['errors']); self.assertEqual(before,self.dump())
        data['commit']='true'; r=self.client.post('/api/teaching/import',data=data,files=self.excel([['Họ tên giáo viên','Phân công học kỳ'],['GV','TIN: 10A1; TIN: missing']]))
        self.assertEqual(r.status_code,200); self.assertTrue(r.json()['errors']); self.assertEqual(before,self.dump())
    def test_project_history_guard(self):
        with main.db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS solver_runs(id TEXT PRIMARY KEY,project_id INTEGER,created TEXT,result TEXT)')
            c.execute('INSERT INTO solver_runs(id,project_id,created,result) VALUES(?,?,?,?)',('history',self.project,'test',json.dumps({'rows':[]})))
        before=self.dump()
        for url in (f'/api/projects/{self.project}','/api/projects?confirm=true'):
            self.assertEqual(self.client.delete(url).status_code,409); self.assertEqual(before,self.dump())
    def test_bulk_delete_rollback(self):
        self.add('subjects','VAN'); before=self.dump()
        self.assertEqual(self.client.delete('/api/subjects?confirm=true').status_code,409); self.assertEqual(before,self.dump())
