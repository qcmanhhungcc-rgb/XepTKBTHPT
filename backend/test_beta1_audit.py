import unittest
import main
from beta1_audit import read_report
import test_alpha5_final as base

class BetaAuditTests(unittest.TestCase):
    setUp=base.ComparisonIntegrationTests.setUp
    add=base.ComparisonIntegrationTests.add
    def test_clean_and_read_only(self):
        before=main.DB.read_bytes()
        report=read_report(main.DB,self.pid)
        self.assertEqual(report['errors'],0)
        self.assertEqual(report['counts']['plans'],1)
        self.assertEqual(main.DB.read_bytes(),before)
    def test_missing_assignment(self):
        with main.db() as c:
            c.execute('DELETE FROM assignments')
        report=read_report(main.DB,self.pid)
        self.assertIn('assignment_mismatch',[i['code'] for i in report['issues']])
    def test_single_teacher_effective(self):
        with main.db() as c:
            c.execute('UPDATE plans SET periods=2')
        report=read_report(main.DB,self.pid)
        self.assertEqual(report['errors'],0)
        self.assertEqual(report['warnings'],1)
    def test_project_selection(self):
        self.assertIn(self.pid,[p['id'] for p in read_report(main.DB)['projects']])
        with self.assertRaises(ValueError):
            read_report(main.DB,999999)
