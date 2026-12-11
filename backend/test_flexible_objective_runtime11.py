import unittest
from threading import Event
from unittest.mock import patch
from ortools.sat.python import cp_model
from flexible_objective_control11 import (
    solve_controlled, validate_objective_bound, validate_seconds,
    MAX_EXACT_OBJECTIVE,
)


class RuntimeTests(unittest.TestCase):
    def test_aggregate_overflow(self):
        m = cp_model.CpModel()
        x = m.new_bool_var("x")
        y = m.new_bool_var("y")
        m.minimize((1 << 52)*x - (1 << 52)*y)
        with self.assertRaisesRegex(ValueError, "Aggregate"):
            validate_objective_bound(m)

    def test_domain_bound(self):
        m = cp_model.CpModel()
        x = m.new_int_var(-3, 5, "x")
        m.minimize(-7*x + 2)
        self.assertEqual(validate_objective_bound(m), 37)

    def test_exact_boundary(self):
        m = cp_model.CpModel()
        x = m.new_bool_var("x")
        m.minimize(MAX_EXACT_OBJECTIVE*x)
        self.assertEqual(validate_objective_bound(m), MAX_EXACT_OBJECTIVE)

    def test_invalid_types(self):
        for value in (None, "1", [], True, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                validate_seconds(value)

    def test_late_cancel_optimal(self):
        cancel = Event()
        class FakeSolver:
            def __init__(self):
                self.parameters = type("Parameters", (), {})()
            def solve(self, model):
                cancel.set()
                return cp_model.OPTIMAL
            def stop_search(self):
                pass
        with patch.object(cp_model, "CpSolver", FakeSolver):
            _, status, cancelled = solve_controlled(None, 1, cancel)
        self.assertEqual(status, cp_model.OPTIMAL)
        self.assertFalse(cancelled)

    def test_cancel_during_search(self):
        for expected in (cp_model.UNKNOWN, cp_model.FEASIBLE):
            cancel, stopped = Event(), Event()
            class FakeSolver:
                def __init__(self):
                    self.parameters = type("Parameters", (), {})()
                def solve(self, model):
                    cancel.set()
                    if not stopped.wait(2):
                        raise AssertionError("Cancellation not delivered")
                    return expected
                def stop_search(self):
                    stopped.set()
            with patch.object(cp_model, "CpSolver", FakeSolver):
                _, status, cancelled = solve_controlled(None, 1, cancel)
            self.assertEqual(status, expected)
            self.assertTrue(cancelled)

    def test_restart_after_cancel(self):
        cancel = Event()
        cancel.set()
        m = cp_model.CpModel()
        _, status, cancelled = solve_controlled(m, 1, cancel)
        self.assertTrue(cancelled)
        cancel.clear()
        _, status, cancelled = solve_controlled(m, 1, cancel)
        self.assertEqual(status, cp_model.OPTIMAL)
        self.assertFalse(cancelled)
