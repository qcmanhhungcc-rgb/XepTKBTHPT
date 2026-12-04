"""Cross-feature regression tests on isolated, synthetic school data."""
import unittest
from pathlib import Path
import main
import test_alpha5_final as fixture
from beta1_audit import read_report
from database import connection


class DataSystemRegression(unittest.TestCase):
    setUp = fixture.ComparisonIntegrationTests.setUp
    add = fixture.ComparisonIntegrationTests.add
    history = fixture.ComparisonIntegrationTests.history

    def integrity(self):
        with connection(main.DB) as c:
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchall(), [('ok',)])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_backup_restore_audit_and_history(self):
        before = read_report(main.DB, self.pid)
        history = self.history()
        self.assertEqual(before['errors'], 0)
        response = self.client.post('/api/data-backup')
        self.assertEqual(response.status_code, 200, response.text)
        saved = Path(response.json()['path'])
        self.assertTrue(saved.is_file())
        with main.db() as c:
            c.execute('DELETE FROM assignments')
        self.assertEqual(read_report(main.DB, self.pid)['errors'], 1)
        response = self.client.post('/api/backup97/restore', json={'name': saved.name, 'confirm': 'PHUC HOI'})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(read_report(main.DB, self.pid), before)
        self.assertEqual(self.history(), history)
        self.integrity()

    def test_plan_matrix_audit_and_rejected_batch(self):
        with main.db() as c:
            p = dict(c.execute('SELECT * FROM plans').fetchone())
        body = dict(mode='plans', term_id=p['term_id'], activity=p['activity'], session=p['session'])
        cell = dict(class_id=p['class_id'], subject_id=p['subject_id'], periods=2)
        response = self.client.post('/api/advanced/matrix', json=dict(body, cells=[cell]))
        self.assertEqual(response.status_code, 200, response.text)
        report = read_report(main.DB, self.pid)
        self.assertEqual(report['errors'], 0)
        with main.db() as c:
            before = list(c.iterdump())
        response = self.client.post('/api/advanced/matrix', json=dict(body, cells=[dict(cell, periods=3), dict(cell, class_id=999999)]))
        self.assertIn(response.status_code, (409, 422), response.text)
        with main.db() as c:
            self.assertEqual(list(c.iterdump()), before)
        self.assertEqual(read_report(main.DB, self.pid), report)
        self.integrity()

    def test_rejected_restore_preserves_data_and_history(self):
        report = read_report(main.DB, self.pid)
        history = self.history()
        response = self.client.post('/api/data-backup')
        self.assertEqual(response.status_code, 200, response.text)
        saved = Path(response.json()['path'])
        saved.write_bytes(b'invalid sqlite')
        response = self.client.post('/api/backup97/restore', json={'name': saved.name, 'confirm': 'PHUC HOI'})
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(read_report(main.DB, self.pid), report)
        self.assertEqual(self.history(), history)
        self.integrity()
