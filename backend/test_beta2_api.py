import unittest
from unittest.mock import patch
import sqlite3
import main
import test_alpha5_final as base
from beta1_audit import read_report

class OperationalAuditTests(unittest.TestCase):
    setUp = base.ComparisonIntegrationTests.setUp
    add = base.ComparisonIntegrationTests.add

    def test_report_matches_cli_without_write(self):
        before = main.DB.read_bytes()
        response = self.client.get(f'/api/audit/operational/{self.pid}')
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), read_report(main.DB, self.pid))
        self.assertEqual(main.DB.read_bytes(), before)

    def test_missing_project(self):
        self.assertEqual(self.client.get('/api/audit/operational/999999').status_code, 404)

    def test_assignment_issue(self):
        with main.db() as c:
            c.execute('DELETE FROM assignments')
        report = self.client.get(f'/api/audit/operational/{self.pid}').json()
        self.assertEqual(report['errors'], 1)
        self.assertEqual(report['issues'][0]['code'], 'assignment_mismatch')

    def test_read_failure(self):
        with patch('beta2_api.read_report', side_effect=sqlite3.OperationalError('private path')):
            response = self.client.get(f'/api/audit/operational/{self.pid}')
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('private path', response.text)

    def test_warning(self):
        with main.db() as c:
            c.execute('UPDATE plans SET periods=2')
        report = self.client.get(f'/api/audit/operational/{self.pid}').json()
        self.assertEqual(report['errors'], 0)
        self.assertEqual(report['warnings'], 1)
