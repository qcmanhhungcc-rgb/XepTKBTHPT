import unittest
from timeframe_engine11 import Timeframe
from teaching_unit_engine11 import TeachingUnit
from flexible_candidates11 import BlockCache, capacities
from solver_integration11 import Candidate

class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.tf=Timeframe(1,[dict(id=100+d*10+p,term_id=1,day=d,session='Chiều',period=p,activity='Chính khóa') for d in (2,3) for p in range(1,6)])
    def unit(self,length=2,legacy=False,periods=4):
        return TeachingUnit((1,), 'Chính khóa','Chiều',periods,length,legacy)
    def test_exact(self):
        for n in range(1,6):
            u=self.unit(n,False,n); self.assertEqual(BlockCache(self.tf).blocks(u),u.candidates(self.tf))
    def test_reuse(self):
        c=BlockCache(self.tf); self.assertIs(c.blocks(self.unit()),c.blocks(self.unit(periods=6)))
    def test_zero(self):
        c=BlockCache(self.tf); self.assertEqual(c.blocks(self.unit(periods=0)),()); self.assertEqual(len(c.blocks(self.unit())),8)
    def test_legacy(self):
        c=BlockCache(self.tf); self.assertEqual(len(c.blocks(self.unit(3,True,3))),2); self.assertEqual(len(c.blocks(self.unit(3,False,3))),6)
    def test_overlap(self):
        cs=[Candidate(0,b,()) for b in ((121,122),(122,123),(123,124))]; self.assertEqual(capacities(self.tf,(3,),cs),(2,))
    def test_days(self):
        cs=[Candidate(0,b,()) for b in self.unit().candidates(self.tf)]; self.assertEqual(capacities(self.tf,(4,2),cs),(4,0))
