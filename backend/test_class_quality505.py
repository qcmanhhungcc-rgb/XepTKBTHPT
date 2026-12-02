import unittest
from class_quality505 import report


class ClassQuality505Tests(unittest.TestCase):
    def run_report(self, groups=None, subjects=None, details=None, occupied=(), slots=None, **kw):
        return report(groups or {}, subjects or {}, details or [], occupied, slots or {}, **kw)

    def test_empty(self):
        self.assertIsNone(self.run_report()['gap_rate_range'])

    def test_gaps(self):
        r = self.run_report({1: {(2, 'Sáng'): {1, 3, 4}}})['classes'][0]
        self.assertEqual((r['periods'], r['gaps'], r['max_consecutive']), (3, 1, 2))

    def test_activity_fills_gap(self):
        r = self.run_report({1: {(2, 'Sáng'): {1, 3}}}, occupied={(1, 5)}, slots={5: dict(day=2, session='Sáng', period=2)})['classes'][0]
        self.assertEqual((r['periods'], r['teaching_periods'], r['activity_periods'], r['gaps']), (3, 2, 1, 0))

    def test_overlap(self):
        r = self.run_report({1: {(2, 'Sáng'): {1}}}, occupied={(1, 5)}, slots={5: dict(day=2, session='Sáng', period=1)})['classes'][0]
        self.assertEqual((r['periods'], r['activity_overlap_periods']), (1, 1))

    def test_scope(self):
        r = self.run_report({1: {}}, occupied={(1, 5), (2, 6)}, slots={5: dict(day=2, session='Chiều', period=1), 6: dict(day=2, session='Sáng', period=1)}, session_scope='morning')
        self.assertTrue(r['partial'])
        self.assertEqual(r['active_classes'], 0)
        self.assertEqual(len(r['classes']), 1)

    def test_subject_distribution(self):
        r = self.run_report({1: {(2, 'Sáng'): {1, 2}}}, {(1, 7, 2, 'Sáng'): [(1, 4, 'Chính khóa'), (1, 4, 'Chính khóa'), (2, 4, 'Chính khóa')]})['classes'][0]['subject_distribution'][0]
        self.assertEqual((r['subject_id'], r['periods'], r['days']), (7, 2, 1))

    def test_penalties(self):
        d = [dict(group='class', id=1, mode='soft', amount=2, weight=.5), dict(group='class', id=1, mode='hard', amount=3, weight=1), dict(group='teacher', id=1, mode='soft', amount=9, weight=9)]
        r = self.run_report({1: {}}, details=d)['classes'][0]
        self.assertEqual((r['advanced_soft_penalty'], r['advanced_hard_violation_units']), (1, 3))

    def test_distribution(self):
        r = self.run_report({1: {(2, 'Sáng'): {1, 3}}, 2: {(2, 'Sáng'): {1, 2}}, 3: {}})
        self.assertEqual((r['active_classes'], r['classes_with_gaps'], r['gap_rate_range']), (2, 1, .5))
