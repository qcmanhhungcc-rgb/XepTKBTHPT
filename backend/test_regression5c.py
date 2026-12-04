"""Cross-feature regression on isolated SQLite, using actual HTTP routes."""
import io
import json
import unittest
from openpyxl import load_workbook
import main
import test_alpha5_final as fixture
from export80 import build, workbook


class UIQualityRegression5C(unittest.TestCase):
    setUp = fixture.ComparisonIntegrationTests.setUp
    add = fixture.ComparisonIntegrationTests.add
    history = fixture.ComparisonIntegrationTests.history

    def book(self, response):
        self.assertEqual(response.status_code, 200, response.text[:300] if response.status_code != 200 else '')
        return load_workbook(io.BytesIO(response.content))

    def test_manual_save_quality_and_output(self):
        with main.db() as c:
            result = json.loads(c.execute("SELECT result FROM solver_runs WHERE id='a'").fetchone()[0])
            result['status'] = 'FEASIBLE'
            c.execute("UPDATE solver_runs SET result=? WHERE id='a'", (json.dumps(result),))
            term = c.execute('SELECT term_id FROM projects WHERE id=?', (self.pid,)).fetchone()[0]
        target = self.add('slots', 'S2', term_id=term, day=2, session='Sáng', period=2)
        row = result['rows'][0]
        before = self.history()
        payload = dict(project_id=self.pid, ops=[dict(kind='move', assignment_id=row['assignment_id'], slot_id=row['slot_id'], target_slot_id=target)], save=False)
        preview = self.client.post('/api/manual/a', json=payload)
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual(preview.json()['rows'][0]['slot_id'], target)
        self.assertEqual(self.history(), before)
        saved = self.client.post('/api/manual/a', json=dict(payload, save=True))
        self.assertEqual(saved.status_code, 200, saved.text)
        rid = saved.json()['run_id']
        self.assertNotEqual(rid, 'a')
        self.assertEqual(len(self.history()), len(before)+1)
        self.assertEqual([r for r in self.history() if r[0]!=rid], before)
        q = self.client.get('/api/solver/quality/'+rid).json()['dashboard']
        self.assertEqual((q['expected'], q['actual'], q['issue_count']), (1,1,0))
        with main.db() as c:
            old = build(c,self.pid,'a',session='Sáng')
            new = build(c,self.pid,rid,session='Sáng')
            self.assertEqual(old['count'], new['count'])
            self.assertTrue(old['tables'][0]['rows'][0][3])
            self.assertFalse(new['tables'][0]['rows'][0][3])
            self.assertTrue(new['tables'][0]['rows'][1][3])
            self.assertEqual(load_workbook(workbook(new)).worksheets[0]['D5'].value,new['tables'][0]['rows'][1][3])

    def test_quality_report_matches_dashboard(self):
        before = self.history()
        q = self.client.get('/api/solver/quality/a').json()['dashboard']
        w = self.book(self.client.get('/api/solver/quality/a?download=true'))
        self.assertEqual(len(w.sheetnames),7)
        metrics = {r[1]:r[2] for r in w['01_Tong_quan'].iter_rows(min_row=2,values_only=True)}
        for label,key in [('Tiết yêu cầu','expected'),('Tiết đã xếp','actual'),('Thông báo lỗi','issue_count'),('Buổi 1 tiết','single_sessions'),('Trống GV','teacher_gaps'),('Trống lớp','class_gaps')]:
            self.assertEqual(metrics[label],q[key])
        self.assertEqual(self.history(),before)

    def test_incompatible_comparison_export(self):
        before = self.history()
        report = self.client.post(self.url,json=['a','partial']).json()
        self.assertFalse(report['comparable'])
        self.assertEqual(report['recommended_ids'],[])
        w = self.book(self.client.post(self.url+'?download=true',json=['a','partial']))
        for r in w['06_So_sanh'].iter_rows(min_row=2,values_only=True):
            self.assertIsNone(r[3]); self.assertIsNone(r[4]); self.assertNotEqual(r[5],'Có')
        self.assertEqual(self.history(),before)
