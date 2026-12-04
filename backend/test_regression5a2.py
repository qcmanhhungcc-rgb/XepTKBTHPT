import io
import unittest
from openpyxl import load_workbook
import main
import test_alpha5_final as fixture

class Regression5A2(unittest.TestCase):
    setUp=fixture.ComparisonIntegrationTests.setUp
    add=fixture.ComparisonIntegrationTests.add
    history=fixture.ComparisonIntegrationTests.history

    def scope(self):
        with main.db() as c:
            p=dict(c.execute('SELECT * FROM plans').fetchone())
        return {k:p[k] for k in ('term_id','activity','session')}

    def test_excel_roundtrip(self):
        scope=self.scope()
        url='/api/teaching/plan-excel944'
        r=self.client.get(url,params=scope)
        self.assertEqual(r.status_code,200,r.text[:200] if r.status_code!=200 else '')
        w=load_workbook(io.BytesIO(r.content));s=w['Ke hoach']
        self.assertEqual(s.max_row,2)
        self.assertEqual(s['C2'].value,1)
        def preview():
            b=io.BytesIO();w.save(b)
            return self.client.post(url+'/preview',data=scope,files={'file':('plan.xlsx',b.getvalue())})
        self.assertEqual(preview().json()['changes'],[])
        s['C2']=3
        self.assertEqual(preview().json()['changes'][0]['periods'],3)
        s.insert_rows(2);s['B2']='Tên môn';s['C2']='TIN';w['Pham vi']['E1']=None
        self.assertEqual(preview().json()['changes'][0]['periods'],3)
        r=self.client.get(url,params=dict(scope,template=True))
        self.assertIsNone(load_workbook(io.BytesIO(r.content))['Ke hoach']['C2'].value)

    def test_reset(self):
        from pathlib import Path
        scope=self.scope();history=self.history()
        url='/api/advanced/reset-teaching'
        body=dict(term_id=scope['term_id'],mode='assignments',confirm='XOA TAT CA')
        self.assertEqual(self.client.post(url,json=dict(body,confirm='')).status_code,422)
        main.activity_gate.start_solver()
        try:self.assertEqual(self.client.post(url,json=body).status_code,409)
        finally:main.activity_gate.finish_solver()
        r=self.client.post(url,json=body);self.assertEqual(r.status_code,200,r.text)
        self.assertTrue(Path(r.json()['backup']).is_file())
        with main.db() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM assignments').fetchone()[0],0)
            self.assertEqual(c.execute('SELECT periods FROM plans').fetchone()[0],1)
        r=self.client.post(url,json=dict(body,mode='plans'));self.assertEqual(r.status_code,200,r.text)
        with main.db() as c:
            self.assertEqual(c.execute('SELECT periods FROM plans').fetchone()[0],0)
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
        self.assertEqual(self.history(),history)
