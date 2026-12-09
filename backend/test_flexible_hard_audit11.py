import unittest
from flexible_hard_audit11 import audit

class AuditTests(unittest.TestCase):
    def report(self, hard=(), valid=True, baseline=True):
        return audit(dict(project_id=1,hard=list(hard),soft=[],errors=[],inventory_valid=valid),dict(term_id=1),dict(step3b_precheck_ok=baseline))
    def test_empty_not_certified(self):
        self.assertFalse(self.report()['compatibility_gate_pass'])
    def test_supported(self):
        r=self.report([dict(stage='3C',source='teacher_limits',rule='max_session')]); self.assertEqual(r['advanced_classified'],1)
    def test_position(self):
        self.assertEqual(self.report([dict(stage='3B',source='fixed_lessons')])['position_classified'],1)
    def test_unsupported(self):
        r=self.report([dict(stage='3C',source='reserve_rules',rule='max_day')]*2); self.assertEqual(r['unsupported_types'][0]['count'],2); self.assertFalse(r['solver_ready'])
    def test_invalid(self):
        self.assertIn('invalid_inventory',self.report(valid=False)['compatibility_gaps'])
    def test_precheck(self):
        self.assertIn('position_precheck_not_passed',self.report(baseline=False)['compatibility_gaps'])
