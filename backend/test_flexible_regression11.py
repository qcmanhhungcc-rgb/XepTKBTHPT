"""Cross-module regression scenarios; synthetic data only."""
import unittest
from copy import deepcopy
from solver_integration11 import compile_preview, build_model
from test_solver_integration11 import fixture, cp_model


def scenario(length=1, periods=1, session='Chiều'):
    r = fixture()
    r['plans'] = r['plans'][:1]
    r['assignments'] = r['assignments'][:1]
    r['plans'][0]['session'] = session
    r['assignments'][0]['actual_periods'] = periods
    r['units'] = [dict(assignment_ids=[1], activity='Chính khóa', session=session,
                       periods=periods, block_length=length, legacy_c123=False)]
    return r


class FlexibleRegression(unittest.TestCase):
    def test_thcs_both_sessions(self):
        r = scenario(session='Cả hai')
        r['slots'] += [dict(s, id=s['id']+100, session='Sáng') for s in r['slots']]
        n, c = compile_preview(r)
        self.assertEqual(n, (1,))
        self.assertEqual(len(c), 10)

    def test_all_block_lengths(self):
        for length in range(1, 6):
            with self.subTest(length=length):
                n,c = compile_preview(scenario(length,length))
                self.assertEqual(n,(1,))
                self.assertEqual(len(c),6-length)
                self.assertTrue(all(len(x.slots)==length for x in c))

    def test_gap_and_activity(self):
        r = scenario(2,2)
        r['slots'][2]['activity']='Học ôn'
        self.assertEqual([c.slots for c in compile_preview(r)[1]],[(1,2),(4,5)])

    def test_no_cross_day(self):
        r = scenario(2,2)
        r['slots'] = [dict(r['slots'][4]),dict(r['slots'][0],day=3)]
        self.assertEqual(compile_preview(r)[1],())

    def test_legacy_vs_flexible(self):
        r = fixture()
        self.assertEqual(len(compile_preview(r)[1]),1)
        r['units'][0]['legacy_c123']=False
        self.assertEqual(len(compile_preview(r)[1]),3)

    def test_shared_room_once(self):
        r = fixture()
        for a in r['assignments']: a['room_id']=7
        c = compile_preview(r)[1][0]
        self.assertEqual(len(c.resources),12)
        self.assertEqual(len(set(c.resources)),12)

    def test_each_resource_ban(self):
        r = fixture()
        for a in r['assignments']: a['room_id']=7
        for kind,target in [('class',2),('teacher',1),('room',7),('subject',1)]:
            with self.subTest(kind=kind):
                self.assertEqual(compile_preview(r,blocked=[(kind,target,2)])[1],())

    def test_no_mutation(self):
        r = fixture(); before=deepcopy(r)
        self.assertEqual(compile_preview(r),compile_preview(r))
        self.assertEqual(r,before)

    @unittest.skipIf(cp_model is None,'OR-Tools unavailable')
    def test_exact_blocks(self):
        r = scenario(2,4)
        n,c=compile_preview(r); m,v=build_model(n,c)
        s=cp_model.CpSolver(); self.assertEqual(s.Solve(m),cp_model.OPTIMAL)
        chosen=[x for x,b in zip(c,v) if s.Value(b)]
        self.assertEqual(len(chosen),2)
        self.assertEqual(len({p for x in chosen for p in x.slots}),4)

    @unittest.skipIf(cp_model is None,'OR-Tools unavailable')
    def test_insufficient_capacity(self):
        m,_=build_model(*compile_preview(scenario(2,6)))
        self.assertEqual(cp_model.CpSolver().Solve(m),cp_model.INFEASIBLE)

    @unittest.skipIf(cp_model is None,'OR-Tools unavailable')
    def test_shared_teacher_conflict(self):
        r=fixture(); r['units']=[dict(r['units'][0],assignment_ids=[i]) for i in (1,2)]
        m,_=build_model(*compile_preview(r))
        self.assertEqual(cp_model.CpSolver().Solve(m),cp_model.INFEASIBLE)
