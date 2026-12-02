import unittest
from performance509 import candidate_index, candidate_positions, SearchMetrics


class PerformanceTests(unittest.TestCase):
    def test_candidates_equivalent(self):
        slots = {4: {'session':'Chiều'}, 2: {'session':'Sáng'}, 9: {'session':'Sáng'}}
        for session in ('Sáng', 'Chiều', 'Cả hai'):
            aa = {1: {'session':session}, 2: {'session':'Cả hai'}}
            def allowed(a, s):
                return a['session'] in ('Cả hai', s['session']) and s is not slots[9]
            expected = [sid for sid in slots if all(allowed(aa[i], slots[sid]) for i in (1,2))]
            self.assertEqual(candidate_positions((1,2), aa, slots, candidate_index(slots), allowed), expected)

    def test_missing_session(self):
        self.assertEqual(candidate_positions((1,), {1:{'session':'Chiều'}}, {}, {}, lambda a,s: True), [])

    def test_metrics_no_solution(self):
        self.assertEqual(SearchMetrics().report(), {'solutions':0,'first_solution_seconds':None})

    def test_metrics_first_solution_preserved(self):
        m = SearchMetrics(); m.record(0.0, 100, 10); m.record(2.0, 80, 20)
        self.assertEqual(m.report(), {'solutions':2,'first_solution_seconds':0.0})
        self.assertEqual((m.objective,m.bound),(80,20))
