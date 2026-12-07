import unittest
from flexible_advanced_diagnostics11 import scenarios
from flexible_advanced_hard11 import add_advanced

class DiagnosticTests(unittest.TestCase):
    def test_scenarios(self):
        self.assertEqual(len(set(scenarios())),6)
        self.assertIn((False,'off'),scenarios())
        self.assertIn((True,'configured'),scenarios())
    def test_policy_off(self):
        add_advanced(None,[],dict(slots=[],units=[],assignments=[],plans=[]),dict(candidates=[]),dict(hard=[]),morning_policy=False)
