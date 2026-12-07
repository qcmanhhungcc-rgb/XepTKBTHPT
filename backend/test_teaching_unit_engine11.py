import unittest
from collections import Counter
from teaching_unit_engine11 import TeachingUnit, from_legacy, split_shared
from timeframe_engine11 import Timeframe
from afternoon955 import actual, effective


def unit(ids=(1,), n=6, length=3, activity='Học ôn', session='Chiều', legacy=False):
    return TeachingUnit(ids, activity, session, n, length, legacy)


def frame():
    return Timeframe(1, [dict(id=100-p, term_id=1, day=2, session='Chiều', period=p, activity='Linh hoạt') for p in range(1,6)])


class TeachingUnitTests(unittest.TestCase):
    def test_legacy_accounting(self):
        for session in ('Sáng','Chiều'):
            for n in range(6):
                r=dict(id=1, periods=n, session=session, activity='Chính khóa')
                self.assertEqual(from_legacy(r).periods, actual(r))
                self.assertEqual(from_legacy(r).block_count,n)
    def test_effective_before_conversion(self):
        r=dict(id=1, periods=1, session='Chiều', activity='Học ôn')
        self.assertEqual(from_legacy(effective({'periods':2},[r])[0]).periods,6)
        self.assertEqual(r['periods'],1)
    def test_legacy_both_rejected(self):
        with self.assertRaises(ValueError): from_legacy(dict(id=1,periods=2,session='Cả hai',activity='Chính khóa'))
    def test_legacy_start(self):
        self.assertEqual(unit(legacy=True).candidates(frame()),((99,98,97),))
    def test_flexible_start(self):
        self.assertEqual(unit().candidates(frame()),((99,98,97),(98,97,96),(97,96,95)))
    def test_official_afternoon_single(self):
        self.assertEqual(len(unit(n=2,length=1,activity='Chính khóa').candidates(frame())),5)
    def test_double(self):
        self.assertEqual(len(unit(n=2,length=2).candidates(frame())),4)
    def test_zero(self):
        self.assertEqual(unit(n=0).candidates(frame()),())
    def test_invalid_quantities(self):
        for n,l in ((-1,1),(True,1),(2,3),(6,0),(6,6),(6,True),(2.0,1)):
            with self.assertRaises(ValueError): unit(n=n,length=l)
    def test_invalid_identity(self):
        for ids in ((),(1,1),(True,),(-1,),[1]):
            with self.assertRaises(ValueError): unit(ids=ids)
    def test_invalid_policy(self):
        for kw in (dict(activity='unknown'),dict(session='unknown'),dict(legacy=True,length=2),dict(legacy=True,session='Sáng')):
            with self.assertRaises(ValueError): unit(**kw)
    def test_shared_conservation(self):
        out=split_shared([unit(),unit(ids=(2,),n=9)],[unit(ids=(1,2),n=3)])
        counts=Counter()
        for u in out:
            for i in u.assignment_ids: counts[i]+=u.periods
        self.assertEqual(counts,{1:6,2:9})
        self.assertEqual(sum(u.periods for u in out),12)
    def test_shared_overallocation(self):
        with self.assertRaises(ValueError): split_shared([unit(),unit(ids=(2,))],[unit(ids=(1,2)),unit(ids=(1,2),n=3)])
    def test_shared_incompatible(self):
        for g in (unit(ids=(1,3)),unit(ids=(1,2),length=2),unit(ids=(1,2),legacy=True),unit(ids=(1,2),activity='Chính khóa')):
            with self.assertRaises(ValueError): split_shared([unit(),unit(ids=(2,))],[g])
    def test_shared_duplicate_individual(self):
        with self.assertRaises(ValueError): split_shared([unit(),unit()],[])
    def test_shared_full(self):
        g=unit(ids=(1,2))
        self.assertEqual(split_shared([unit(),unit(ids=(2,))],[g]),(g,))
