import unittest
from collections import defaultdict
from manual70 import first_conflict

class IndexedConflicts(unittest.TestCase):
 def setUp(self):
  self.a=(1,10); self.b=(2,20); self.c=(3,30)
  self.res={self.a:{('teacher_id',1)},self.b:{('teacher_id',1)},self.c:{('class_id',2)}}
  self.occ=defaultdict(list)
  for u,rs in self.res.items():
   for r in rs:self.occ[u[1],r].append(u)
 def test_stationary(self):
  self.assertEqual(first_conflict({self.a:20},self.res,self.occ),(self.a,self.b))
 def test_swap(self):
  self.assertIsNone(first_conflict({self.a:20,self.b:10},self.res,self.occ))
 def test_moved_collision(self):
  self.assertEqual(first_conflict({self.a:40,self.b:40},self.res,self.occ),(self.a,self.b))
 def test_unrelated(self):
  self.assertIsNone(first_conflict({self.a:30},self.res,self.occ))
