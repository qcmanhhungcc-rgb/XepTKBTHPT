import unittest
try:
    from ortools.sat.python import cp_model
except ImportError:
    cp_model = None
from conflict3c import mark, analyze

@unittest.skipIf(cp_model is None, 'OR-Tools unavailable')
class ConflictTests(unittest.TestCase):
    def test_core_and_original(self):
        m = cp_model.CpModel(); x = m.NewBoolVar('x'); groups=[]
        m.Add(x == 0); mark(m, groups, 0, 'zero')
        m.Add(x == 1); mark(m, groups, 1, 'one')
        before = str(m.Proto())
        result = analyze(m, groups)
        self.assertEqual(result['status'], 'INFEASIBLE')
        self.assertEqual(set(result['groups']), {'zero','one'})
        self.assertEqual(str(m.Proto()), before)
        self.assertTrue(result['minimal'])
    def test_cancel(self):
        import threading
        stop=threading.Event(); stop.set()
        self.assertEqual(analyze(cp_model.CpModel(), [], stop)['status'], 'cancelled')
    def test_base_conflict(self):
        m=cp_model.CpModel(); m.Add(False)
        result=analyze(m, [])
        self.assertEqual(result['status'], 'INFEASIBLE')
        self.assertEqual(result['groups'], [])
