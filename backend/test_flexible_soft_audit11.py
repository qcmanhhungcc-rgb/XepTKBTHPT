import unittest
import json
from copy import deepcopy
from flexible_soft_audit11 import audit, profile
from optimization import DEFAULT

class SoftAuditTests(unittest.TestCase):
    def setUp(self):
        self.data=dict(term_id=1,plans=[dict(plan_id=1,class_id=2,subject_id=3)],assignments=[dict(plan_id=1,teacher_id=4)])
        self.rules=dict(project_id=1,term_id=1,hard=[],soft=[],errors=[],inventory_valid=True,optimization_profiles=[])
    def rule(self,key='compact',mode='soft',target=4):
        return dict(source='teacher_limits',kind='teacher',target_id=target,rule=key,mode=mode,config=dict(mode=mode,weight=80))
    def report(self): return audit(self.data,self.rules)
    def test_defaults(self): self.assertEqual(self.report()['implicit_soft'],6)
    def test_explicit(self):
        self.rules['soft']=[self.rule()]; r=self.report(); self.assertTrue(r['audit_valid']); self.assertEqual(r['explicit_accounted'],1); self.assertEqual(r['implicit_soft'],5); self.assertEqual(next(t['coefficient'] for t in r['terms'] if t['origin']=='explicit'),800000)
    def test_hard_precedence(self):
        self.rules['hard']=[self.rule('max_session','hard')]; self.assertFalse(any(t['rule']=='max_session' for t in self.report()['terms']))
    def test_zero(self):
        self.rules['soft']=[self.rule()]; self.rules['optimization_profiles']=[dict(config=json.dumps(dict(preset='custom',weights=dict(DEFAULT,teacher_compact=0))))]; self.assertEqual(self.report()['zero_coefficient'],1)
    def test_position(self):
        self.rules['soft']=[dict(source='room_rules',kind='room',target_id=1,slot_id=2,rule='Ưu tiên tiết',mode='soft',original={'weight':80})]; self.assertEqual(self.report()['terms'][0]['coefficient'],-480000)
    def test_reserve(self):
        self.rules['soft']=[dict(source='reserve_rules',mode='soft',original={'subject_id':3},config={'weight':70,'value':1,'present':True,'mode':'soft'})]; self.assertEqual(self.report()['terms'][0]['coefficient'],700000)
    def test_invalid_profile(self):
        self.rules['optimization_profiles']=[dict(config='{}')]; self.assertFalse(self.report()['audit_valid'])
    def test_inactive(self):
        self.rules['soft']=[self.rule(target=99)]; self.assertEqual(self.report()['inactive_advanced'],1)
    def test_no_mutation(self):
        before=deepcopy((self.data,self.rules)); r=self.report(); self.assertEqual(before,(self.data,self.rules)); self.assertFalse(r['objective_ready']); self.assertFalse(r['persisted'])
    def test_unknown(self):
        self.rules['soft']=[dict(source='unknown',mode='soft')]; self.assertFalse(self.report()['audit_valid'])
    def test_duplicate(self):
        self.rules['soft']=[self.rule(),self.rule()]; self.assertFalse(self.report()['audit_valid'])
    def test_profile_mismatch(self):
        self.assertEqual(profile([dict(config=json.dumps(dict(preset='balanced',weights=dict(DEFAULT,position=0))))])['preset'],'custom')
