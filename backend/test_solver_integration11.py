import unittest
from solver_integration11 import compile_preview, build_model
try:
    from ortools.sat.python import cp_model
except ImportError:
    cp_model = None


def fixture():
    return dict(format='legacy-preview-v1',ready=True,errors=[],term_id=1,
        slots=[dict(id=i,term_id=1,day=2,session='Chiều',period=i,activity='Linh hoạt') for i in range(1,6)],
        plans=[dict(id=i,term_id=1,class_id=i,subject_id=1,activity='Chính khóa',session='Chiều') for i in (1,2)],
        assignments=[dict(id=i,plan_id=i,teacher_id=1,room_id=None,actual_periods=3) for i in (1,2)],
        units=[dict(assignment_ids=[1,2],activity='Chính khóa',session='Chiều',periods=3,block_length=3,legacy_c123=True)])

class Integration(unittest.TestCase):
    def test_legacy(self):
        n,c=compile_preview(fixture()); self.assertEqual(n,(1,)); self.assertEqual([x.slots for x in c],[(1,2,3)])
        self.assertEqual(len(c[0].resources),9)
    def test_flexible(self):
        r=fixture(); r['units'][0]['legacy_c123']=False
        self.assertEqual([x.slots for x in compile_preview(r)[1]],[(1,2,3),(2,3,4),(3,4,5)])
    def test_blocked(self):
        self.assertEqual(compile_preview(fixture(),blocked=[('subject',1,2)])[1],())
    def test_occupied(self):
        self.assertEqual(compile_preview(fixture(),occupied=[(2,3)])[1],())
    def test_totals(self):
        r=fixture(); r['assignments'][0]['actual_periods']=6
        with self.assertRaises(ValueError): compile_preview(r)
    def test_teacher(self):
        r=fixture(); r['assignments'][0]['teacher_id']=2
        with self.assertRaises(ValueError): compile_preview(r)
    def test_not_ready(self):
        r=fixture(); r['ready']=False
        with self.assertRaises(ValueError): compile_preview(r)
    @unittest.skipIf(cp_model is None,'OR-Tools unavailable')
    def test_cp_sat(self):
        for blocked, expected in [((),cp_model.OPTIMAL),([('teacher',1,2)],cp_model.INFEASIBLE)]:
            m,v=build_model(*compile_preview(fixture(),blocked=blocked)); self.assertEqual(cp_model.CpSolver().Solve(m),expected)
