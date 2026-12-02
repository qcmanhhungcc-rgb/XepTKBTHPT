import unittest
from teacher_quality504 import describe, report


class TeacherQuality504Tests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(describe({})['max_consecutive'], 0)
        self.assertIsNone(report({}, [])['gap_rate_range'])

    def test_gaps_and_runs(self):
        r = describe({(2, 'Sáng'): [1, 1, 3, 4, 5]})
        self.assertEqual((r['periods'], r['gaps'], r['max_consecutive']), (4, 1, 3))

    def test_sessions_do_not_bridge(self):
        r = describe({(2, 'Sáng'): {4, 5}, (2, 'Chiều'): {1, 2}})
        self.assertEqual((r['max_consecutive'], r['dual_session_days'], r['max_daily_load']), (2, 1, 4))

    def test_empty_session(self):
        self.assertEqual(describe({(2, 'Sáng'): set()})['sessions'], 0)

    def test_scope(self):
        self.assertTrue(report({}, [], session_scope='morning')['partial'])
        self.assertTrue(report({}, [], partial=True)['partial'])
        self.assertFalse(report({}, [])['partial'])

    def test_penalty_scope(self):
        details = [dict(group='teacher', id=1, mode='soft', amount=2, weight=.5),
                   dict(group='teacher', id=1, mode='hard', amount=3, weight=100),
                   dict(group='class', id=1, mode='soft', amount=9, weight=9)]
        r = report({1: {(2, 'Sáng'): {1}}}, details)['teachers'][0]
        self.assertEqual((r['advanced_soft_penalty'], r['advanced_hard_violation_units']), (1, 3))

    def test_distribution(self):
        r = report({1: {(2, 'Sáng'): {1, 3}}, 2: {(2, 'Sáng'): {1, 2}}, 3: {}}, [])
        self.assertEqual((r['active_teachers'], r['teachers_with_gaps'], r['total_gaps'], r['gap_rate_range']), (2, 1, 1, .5))
