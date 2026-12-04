import unittest
from teacher_objective100 import daily_range, add_daily_range
from teacher_quality504 import describe, report
from constraint_catalog502 import validate_limits
from teacher_limits import LIMITS, SOFT
from optimization import quality_config, DEFAULT
from fastapi import HTTPException

class TeacherObjectiveTests(unittest.TestCase):
    def test_range(self):
        self.assertEqual(daily_range([3,4,4,4,3,3]),1)
    def test_inactive(self):
        self.assertEqual(daily_range([0,4,0,4]),0)
        self.assertEqual(daily_range([]),0)
    def test_single(self):
        self.assertEqual(describe({(2,'Sáng'):[1,1],(2,'Chiều'):[1,2,3]})['single_sessions'],1)
    def test_total(self):
        self.assertEqual(report({1:{(2,'Sáng'):[1]},2:{(3,'Sáng'):[2]}},[])['total_single_sessions'],2)
    def test_config(self):
        cfg={'avoid_single':{'mode':'soft','weight':95,'value':0}}
        validate_limits(cfg,LIMITS,SOFT)
        self.assertEqual(quality_config(cfg,DEFAULT,'teacher')['avoid_single']['weight'],950000)
        self.assertNotIn('avoid_single',quality_config({},DEFAULT,'teacher'))
    def test_reject_hard(self):
        with self.assertRaises(HTTPException):
            validate_limits({'avoid_single':{'mode':'hard','weight':95}},LIMITS,SOFT)
    def test_cp_range(self):
        try:
            from ortools.sat.python import cp_model
        except ImportError:
            self.skipTest('OR-Tools unavailable')
        for loads in ([0,0],[0,3,4,4],[5,0],[1,5,2]):
            m=cp_model.CpModel(); pairs=[]
            for n in loads:
                on=m.NewBoolVar('on'); m.Add(on==int(n>0)); pairs.append((on,n))
            v=add_daily_range(m,pairs); solver=cp_model.CpSolver()
            self.assertIn(solver.Solve(m),(cp_model.OPTIMAL,cp_model.FEASIBLE))
            self.assertEqual(solver.Value(v),daily_range(loads))

    def test_balance_order(self):
        from teacher_objective100 import daily_balance
        a,b,c = [2,5,3,5,5,3],[2,4,4,4,5,4],[3,4,4,4,4,4]
        self.assertGreater(daily_balance(a),daily_balance(b))
        self.assertGreater(daily_balance(b),daily_balance(c))
        self.assertEqual(daily_balance([0,4,4,0]),0)

    def test_overload_config(self):
        cfg={'avoid_overload':{'mode':'soft','weight':85,'value':4}}
        validate_limits(cfg,LIMITS,SOFT)
        for mode,value in [('hard',4),('soft',0),('soft',11)]:
            with self.assertRaises(HTTPException):
                validate_limits({'avoid_overload':{'mode':mode,'weight':85,'value':value}},LIMITS,SOFT)

    def test_cp_balance(self):
        try:
            from ortools.sat.python import cp_model
        except ImportError:
            self.skipTest('OR-Tools unavailable')
        from teacher_objective100 import daily_balance, add_daily_balance
        for loads in ([0,0],[0,3,4,4],[5,0],[2,5,3,5,5,3],[2,4,4,4,5,4]):
            m=cp_model.CpModel(); pairs=[]
            for n in loads:
                on=m.NewBoolVar('on'); m.Add(on==int(n>0)); pairs.append((on,n))
            v=add_daily_balance(m,pairs); solver=cp_model.CpSolver()
            self.assertIn(solver.Solve(m),(cp_model.OPTIMAL,cp_model.FEASIBLE))
            self.assertEqual(solver.Value(v),daily_balance(loads))
