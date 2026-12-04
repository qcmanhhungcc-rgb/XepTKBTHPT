import unittest
from diagnosis100 import teacher_capacity, teacher_issues

class CapacityTests(unittest.TestCase):
    def setUp(self):
        self.slots = {d*10+p:dict(day=d,session='Sáng',period=p) for d in (2,3) for p in range(1,6)}
        self.slots.update({100+p:dict(day=2,session='Chiều',period=p) for p in (1,2,3)})
    def check(self, demand, **rules):
        return teacher_capacity(self.slots,set(self.slots),demand,{k:dict(mode='hard',value=v) for k,v in rules.items()})
    def test_max_session(self):
        self.assertFalse(self.check((9,0),max_session=4))
        self.assertTrue(self.check((8,0),max_session=4))
    def test_min_session(self):
        self.assertFalse(self.check((1,0),min_session=2))
        self.assertFalse(self.check((5,0),min_session=3,max_session=4))
    def test_afternoon(self):
        self.assertFalse(self.check((0,3),max_session=2))
        self.assertTrue(self.check((0,3),min_session=2))
    def test_week(self):
        self.assertFalse(self.check((6,3),max_sessions=2))
        self.assertFalse(self.check((6,0),max_days=1))
    def test_day(self):
        self.assertFalse(self.check((8,3),max_day=5))
    def test_soft(self):
        self.assertTrue(teacher_capacity(self.slots,set(self.slots),(1,0),{'min_session':{'mode':'soft','value':2}}))
    def test_group_count(self):
        aa={i:dict(teacher_id=1,session='Sáng') for i in (1,2)}
        cfg={1:{'max_session':dict(mode='hard',value=4)}}
        self.assertEqual(teacher_issues(self.slots,aa,[[1,2]],[4],{0:{21,22,23,24}},cfg,{1:'A'}),[])
        self.assertIn('Giáo viên A',teacher_issues(self.slots,aa,[[1,2]],[5],{0:{21,22,23,24,25}},cfg,{1:'A'})[0])
    def test_subject_days(self):
        from diagnosis100 import subject_issues
        aa={1:dict(class_id=1,subject_id=2,session='Sáng')}
        args=(self.slots,aa,[[1]],[3],{0:{21,22,31}})
        names={'classes':{1:'10A1'},'subjects':{2:'Toán'}}
        self.assertIn('10A1',subject_issues(*args,{},names)[0])
        self.assertEqual(subject_issues(*args,{2:1},names),[])

    def test_minimal_conflict(self):
        from diagnosis100 import minimal_conflict
        cfg={k:dict(mode='hard',value=v) for k,v in dict(max_session=4,max_days=1,max_day=20).items()}
        core=minimal_conflict(self.slots,set(self.slots),(5,0),cfg)
        self.assertEqual(set(core),{'max_session','max_days'})
        for k in core:
            self.assertTrue(teacher_capacity(self.slots,set(self.slots),(5,0),{j:r for j,r in core.items() if j!=k}))
    def test_conflict_empty(self):
        from diagnosis100 import minimal_conflict
        self.assertEqual(minimal_conflict(self.slots,set(),(1,0),{}),{})
    def test_conflict_feasible(self):
        from diagnosis100 import minimal_conflict
        self.assertIsNone(minimal_conflict(self.slots,set(self.slots),(1,0),{}))
