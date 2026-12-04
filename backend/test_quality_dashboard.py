import unittest
from quality_dashboard import summarize

class DashboardTests(unittest.TestCase):
    def fixture(self):
        return dict(expected=10,actual=9,issues=['missing'],scope=None,fixed_ok=1,fixed_total=2,
                    teacher_quality=dict(teachers=[dict(single_sessions=1,sessions_over_four=2)],active_teachers=1,total_single_sessions=1,total_gaps=3),
                    class_quality=dict(classes=[dict(activity_periods=2)],active_classes=1,total_gaps=1),
                    subject_quality=dict(required_double_periods=2,missing_double_periods=1,unexpected_double_periods=0))
    def test_totals(self):
        d=summarize(self.fixture())
        self.assertEqual((d['completion_percent'],d['issue_count'],d['activity_periods'],d['sessions_over_four']),(90,1,2,2))
        self.assertEqual(d['actual'],9)
    def test_partial(self):
        self.assertTrue(summarize(self.fixture(),'morning')['partial'])
        self.assertTrue(summarize(dict(self.fixture(),scope=[1]))['partial'])
        self.assertFalse(summarize(self.fixture(),'both')['partial'])
    def test_zero_and_over(self):
        self.assertIsNone(summarize(dict(self.fixture(),expected=0))['completion_percent'])
        self.assertEqual(summarize(dict(self.fixture(),actual=11))['completion_percent'],110)
