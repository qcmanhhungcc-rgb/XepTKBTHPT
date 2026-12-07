"""End-to-end solver regressions; never use the user's database."""
import unittest
from collections import Counter
from fastapi import HTTPException
import main
from solver60 import execute_snapshot
import test_alpha5_final as fixture

try:
    from ortools.sat.python import cp_model
except ImportError:
    cp_model = None


@unittest.skipIf(cp_model is None, 'OR-Tools required for real solver regression')
class SolverRegression5B(unittest.TestCase):
    setUp = fixture.ComparisonIntegrationTests.setUp
    add = fixture.ComparisonIntegrationTests.add
    history = fixture.ComparisonIntegrationTests.history

    def setup_ids(self):
        with main.db() as c:
            p = dict(c.execute('SELECT * FROM plans').fetchone())
            a = dict(c.execute('SELECT * FROM assignments').fetchone())
            s = dict(c.execute('SELECT * FROM slots').fetchone())
        return p, a, s

    def run_solver(self, **kwargs):
        before = len(self.history())
        r = execute_snapshot(main, self.pid, 10, workers=1, **kwargs)
        self.assertIn(r['status'], ('OPTIMAL', 'FEASIBLE'), r)
        self.assertEqual(len(self.history()), before + 1)
        self.assertTrue(any(x[0] == r['run_id'] for x in self.history()))
        return r

    def test_fixed_and_blocked_and_partial(self):
        p, a, s = self.setup_ids()
        term = p['term_id']
        cl = self.add('classes', '10A2', grade=10, size=40, session='Cả hai')
        other = self.add('plans', 'KH2', term_id=term, class_id=cl, subject_id=p['subject_id'], activity='Chính khóa', session='Sáng', periods=1)
        aid = self.add('assignments', 'PC2', plan_id=other, teacher_id=a['teacher_id'], periods=1)
        s2 = self.add('slots', 'S2', term_id=term, day=2, session='Sáng', period=2)
        s3 = self.add('slots', 'S3', term_id=term, day=2, session='Sáng', period=3)
        self.add('fixed_lessons', 'F', project_id=self.pid, assignment_id=a['id'], slot_id=s['id'])
        self.add('teacher_rules', 'R', project_id=self.pid, target_id=a['teacher_id'], slot_id=s3, kind='Cấm tiết')
        r = self.run_solver()
        expected = {(a['id'], s['id']), (aid, s2)}
        self.assertEqual(Counter((x['assignment_id'], x['slot_id']) for x in r['rows']), Counter(expected))
        new = self.run_solver(ids=[cl], base_run_id=r['run_id'])
        fields = ('assignment_id','slot_id','class_id','subject_id','teacher_id','room_id')
        outside = lambda result: Counter(tuple(x[k] for k in fields) for x in result['rows'] if x['class_id'] != cl)
        self.assertEqual(outside(new), outside(r))
        self.assertNotEqual(new['run_id'], r['run_id'])

    def test_afternoon_block_and_activity(self):
        p, a, s = self.setup_ids()
        term = p['term_id']
        plan = self.add('plans', 'KH-C', term_id=term, class_id=p['class_id'], subject_id=p['subject_id'], activity='Học ôn', session='Chiều', periods=1)
        aid = self.add('assignments', 'PC-C', plan_id=plan, teacher_id=a['teacher_id'], periods=1)
        slots = {(d,n): self.add('slots', f'C{d}-{n}', term_id=term, day=d, session='Chiều', period=n) for d in (2,3) for n in (1,2,3)}
        activity = self.client.get('/api/activities').json()[0]['id']
        self.add('class_activities', 'LD', project_id=self.pid, class_id=p['class_id'], slot_id=slots[2,1], activity_id=activity)
        r = self.run_solver(session_scope='afternoon')
        self.assertEqual(Counter((x['assignment_id'], x['slot_id']) for x in r['rows']), Counter((aid,slots[3,n]) for n in (1,2,3)))

    def test_reset_and_reassign(self):
        p, a, s = self.setup_ids()
        self.run_solver()
        response = self.client.post('/api/advanced/reset-teaching', json=dict(term_id=p['term_id'], mode='assignments', confirm='XOA TAT CA'))
        self.assertEqual(response.status_code, 200, response.text)
        before = self.history()
        with self.assertRaises(HTTPException) as error:
            execute_snapshot(main, self.pid, 10, workers=1)
        self.assertEqual(error.exception.status_code, 422)
        self.assertEqual(self.history(), before)
        teacher = self.add('teachers', 'GV-MOI')
        aid = self.add('assignments', 'PC-MOI', plan_id=p['id'], teacher_id=teacher, periods=1)
        r = self.run_solver()
        self.assertEqual([(x['assignment_id'],x['teacher_id'],x['slot_id']) for x in r['rows']], [(aid,teacher,s['id'])])

    def test_diagnostics_feasibility_only(self):
        from diagnostics4a import analyze
        before=self.history()
        with main.db() as c:
            r=analyze(c,self.pid,session_scope='morning',seconds=10,workers=1)
        self.assertEqual(r['baseline'],'FEASIBLE',r)
        self.assertEqual(r['tests'][0]['periods'],1)
        self.assertEqual(self.history(),before)
