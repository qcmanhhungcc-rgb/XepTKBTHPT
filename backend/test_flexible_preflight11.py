import unittest
from flexible_preflight11 import capacity_report, changed_rules
from solver_integration11 import Candidate

class PreflightTests(unittest.TestCase):
    def fixture(self):
        slots=[dict(id=i,day=2+(i-1)//5,session='Sáng',period=(i-1)%5+1) for i in range(1,21)]
        data=dict(slots=slots,assignments=[dict(assignment_id=i,teacher_id=80) for i in (1,2)],units=[dict(assignment_ids=[1,2],actual_periods=15)])
        adapted=dict(candidates=[Candidate(0,(i,),(('teacher',80,i),)) for i in range(1,21)])
        rules=dict(hard=[dict(source='teacher_limits',rule='max_session',target_id=80,config=dict(value=3))])
        return data,adapted,rules
    def test_deficit(self):
        r=capacity_report(*self.fixture())[0]
        self.assertEqual((r['required_periods'],r['capacity_upper_bound'],r['deficit'],r['proposed_max_session']),(15,12,3,4))
    def test_shared_count_once(self):
        self.assertEqual(capacity_report(*self.fixture())[0]['required_periods'],15)
    def test_no_limit(self):
        d,a,r=self.fixture(); r['hard']=[]
        self.assertEqual(capacity_report(d,a,r)[0]['capacity_upper_bound'],20)
    def test_no_candidates(self):
        d,a,r=self.fixture(); a['candidates']=[]
        x=capacity_report(d,a,r)[0]; self.assertEqual(x['deficit'],15); self.assertIsNone(x['proposed_max_session'])
    def test_independent_copy(self):
        _,_,r=self.fixture(); x=changed_rules(r,80,4)
        self.assertEqual(r['hard'][0]['config']['value'],3); self.assertEqual(x['hard'][0]['config']['value'],4)
    def test_invalid_change(self):
        _,_,r=self.fixture()
        with self.assertRaises(ValueError): changed_rules(r,80,2)
