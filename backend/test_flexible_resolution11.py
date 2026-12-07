import unittest
from unittest.mock import patch
from flexible_resolution11 import resolve, fingerprint

class ResolutionTests(unittest.TestCase):
    def setUp(self):
        self.data={'term_id':1}; self.rules={'hard':[]}; self.args=(self.data,self.rules,{},[],{})
        self.p=dict(snapshot=fingerprint(self.data,self.rules),teacher_id=80,old_limit=3,new_limit=4)
        self.stack=[]
        for name,value in [('classify',([],[])),('capacity_report',[dict(teacher_id=80,max_session=3,proposed_max_session=4,deficit=3)]),('changed_rules',{})]:
            p=patch('flexible_resolution11.'+name,return_value=value); self.addCleanup(p.stop); p.start()
        p=patch('flexible_resolution11.verify'); self.addCleanup(p.stop); self.verify=p.start()
        self.bad=dict(status='INFEASIBLE',verified=False); self.good=dict(status='OPTIMAL',verified=True)
        self.verify.side_effect=[self.bad,self.good]
    def test_proposal(self):
        r=resolve(*self.args); self.assertEqual(r['state'],'awaiting_confirmation'); self.assertEqual(r['proposals'][0]['confirmation'],self.p); self.assertFalse(r['persisted'])
    def test_confirm(self):
        r=resolve(*self.args,confirmation=self.p); self.assertEqual(r['state'],'confirmed_preview'); self.assertFalse(r['solver_ready']); self.assertEqual(self.verify.call_count,2)
    def test_stale(self):
        self.data['term_id']=2; self.assertEqual(resolve(*self.args,confirmation=self.p)['state'],'stale_confirmation'); self.verify.assert_not_called()
    def test_invalid(self):
        self.assertEqual(resolve(*self.args,confirmation=dict(self.p,new_limit=5))['state'],'invalid_confirmation'); self.assertEqual(self.verify.call_count,1)
    def test_unknown(self):
        self.verify.side_effect=[dict(status='UNKNOWN',verified=False)]; self.assertEqual(resolve(*self.args)['state'],'undetermined')
    def test_original(self):
        self.verify.side_effect=[self.good]; self.assertEqual(resolve(*self.args)['state'],'original_feasible')
    def test_failed_recheck(self):
        self.verify.side_effect=[self.bad,self.bad]; self.assertEqual(resolve(*self.args,confirmation=self.p)['state'],'confirmation_not_verified')
    def test_unsupported(self):
        with patch('flexible_resolution11.classify',return_value=([],[{}])):
            self.assertEqual(resolve(*self.args)['state'],'unsupported_hard'); self.verify.assert_not_called()
