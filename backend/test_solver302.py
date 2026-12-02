import unittest
from solver60 import decision_groups, adjacent_pairs

class Solver302Test(unittest.TestCase):
 def test_complete_block(self):
  slots={i:dict(day=2,session='Chiều',period=i) for i in range(1,5)}
  self.assertEqual(list(decision_groups(slots,slots)),[(1,2,3)])
 def test_incomplete_block(self):
  slots={i:dict(day=2,session='Chiều',period=i) for i in (1,3)}
  self.assertEqual(list(decision_groups(slots,slots)),[])
 def test_morning(self):
  slots={i:dict(day=2,session='Sáng',period=i) for i in range(1,5)}
  self.assertEqual(list(decision_groups(slots,slots)),[(1,),(2,),(3,),(4,)])
 def test_pairs(self):
  entries=[(1,'a',0,'Chính khóa'),(2,'b',0,'Chính khóa'),(2,'c',1,'Chính khóa'),(3,'d',0,'Học ôn')]
  self.assertEqual(list(adjacent_pairs(entries)),[(1,'a',0,'b')])
