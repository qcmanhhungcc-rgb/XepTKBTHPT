import unittest
from timeframe_engine11 import Timeframe


def row(i, p, a='Chính khóa', session='Chiều', day=2, term=1):
    return dict(id=i, term_id=term, day=day, session=session, period=p, activity=a)


class TimeframeEngineTests(unittest.TestCase):
    def test_afternoon_official(self):
        self.assertEqual(Timeframe(1,[row(9,4)]).candidates('Chính khóa'), (9,))
    def test_mixed_activity(self):
        t=Timeframe(1,[row(1,1),row(2,2,'Học ôn'),row(3,3,'Linh hoạt')])
        self.assertEqual(t.candidates('Chính khóa'),(1,3))
        self.assertEqual(t.candidates('Học ôn'),(2,3))
    def test_legacy_blank(self):
        self.assertEqual(Timeframe(1,[row(1,1,None),row(2,2,'')]).candidates('Học ôn'),(1,2))
    def test_disabled_and_missing(self):
        t=Timeframe(1,[row(1,1),row(2,2,'Không sử dụng'),row(4,4)])
        self.assertEqual(t.blocks('Chính khóa',2),())
    def test_blocks_use_coordinates_not_ids(self):
        t=Timeframe(1,[row(99,2),row(7,1),row(4,3)])
        self.assertEqual(t.blocks('Chính khóa',2),((7,99),(99,4)))
        self.assertEqual(t.blocks('Chính khóa',3),((7,99,4),))
    def test_no_cross_session_or_day(self):
        t=Timeframe(1,[row(1,5,session='Sáng'),row(2,1),row(3,5),row(4,1,day=3)])
        self.assertEqual(t.blocks('Chính khóa',2),())
        self.assertEqual(t.candidates('Chính khóa','Sáng'),(1,))
    def test_duplicate(self):
        for rows in ([row(1,1),row(2,1)],[row(1,1),row(1,2)]):
            with self.assertRaises(ValueError): Timeframe(1,rows)
    def test_invalid(self):
        for r in (row(1,6),row(1,1,term=2),row(1,1,day=9),row(1,1,'unknown')):
            with self.assertRaises(ValueError): Timeframe(1,[r])
    def test_empty(self):
        self.assertEqual(Timeframe(1,[]).blocks('Chính khóa',1),())
    def test_invalid_query(self):
        t=Timeframe(1,[])
        for n in (0,6,True):
            with self.assertRaises(ValueError): t.blocks('Chính khóa',n)
        with self.assertRaises(ValueError): t.candidates('unknown')
    def test_snapshot(self):
        r=row(1,1); t=Timeframe(1,[r]); r['activity']='Không sử dụng'
        self.assertEqual(t.candidates('Chính khóa'),(1,))
        with self.assertRaises(TypeError): t.by_id[2]=None
    def test_full_grid(self):
        rows=[row(i+1,p,session=s,day=d) for i,(d,s,p) in enumerate((d,s,p) for d in range(2,9) for s in ('Sáng','Chiều') for p in range(1,6))]
        t=Timeframe(1,rows)
        self.assertEqual(len(t.candidates('Chính khóa')),70)
        self.assertEqual(len(t.blocks('Chính khóa',2)),56)
        self.assertEqual(len(t.blocks('Chính khóa',5)),14)
