import unittest
from subject_quality506 import report


class SubjectQuality506Tests(unittest.TestCase):
    def check(self, entries=(), target=0, shift='Sáng', result=None, details=()):
        return report({(1, 2, 2, shift): entries} if entries else {}, {4: dict(class_id=1, subject_id=2, activity='Chính khóa', session=shift)}, {2: target}, details, result or {})['subjects'][0]

    def test_missing(self):
        self.assertEqual(self.check(target=1)['missing_double_periods'], 1)

    def test_pair(self):
        r = self.check([(1,4,'Chính khóa'),(2,4,'Chính khóa')], 1)
        self.assertEqual((r['double_periods'],r['missing_double_periods']), (1,0))

    def test_unexpected(self):
        self.assertEqual(self.check([(1,4,'Chính khóa'),(2,4,'Chính khóa')])['unexpected_double_periods'], 1)

    def test_different_assignment(self):
        self.assertEqual(self.check([(1,4,'Chính khóa'),(2,5,'Chính khóa')])['invalid_morning_sessions'], 1)

    def test_nonadjacent(self):
        self.assertEqual(self.check([(1,4,'Chính khóa'),(3,4,'Chính khóa')])['invalid_morning_sessions'], 1)

    def test_afternoon(self):
        r = self.check([(i,4,'Ôn tập') for i in (1,2,3)], 1, 'Chiều', {'afternoon_unit':'block3','session_scope':'afternoon'})
        self.assertEqual((r['afternoon_blocks'],r['double_periods'],r['required_double_periods']), (1,0,0))

    def test_invalid_block(self):
        self.assertEqual(self.check([(1,4,'Ôn tập'),(3,4,'Ôn tập')], shift='Chiều', result={'afternoon_unit':'block3'})['invalid_afternoon_blocks'], 1)

    def test_duplicate(self):
        self.assertEqual(self.check([(1,4,'Chính khóa')]*2)['periods'], 1)

    def test_details(self):
        d = [dict(group='subject',id=2,class_id=cl,mode='soft',amount=2,weight=.5) for cl in (1,2)]
        self.assertEqual(self.check(details=d)['advanced_soft_penalty'], 1)
