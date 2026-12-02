import unittest
from swap508 import impact, rank, new_issues
import test_manual956
from unittest.mock import patch
from fastapi import HTTPException
import manual70

class Ranking(unittest.TestCase):
 def test_impact(self):
  rows=[dict(class_id=1,teacher_id=2)]*3+[dict(class_id=2,teacher_id=2)]*3
  self.assertEqual(impact(rows,[1]),dict(periods=6,units=1,classes=2,teachers=1))
 def test_rank(self):
  def option(n,cost,hard=0):
   return dict(after=dict(hard=hard,cost=cost,gaps=0,class_gaps=0),impact=dict(periods=n,classes=1,teachers=1,units=1))
  self.assertLess(rank(option(2,100)),rank(option(3,0)))
  self.assertLess(rank(option(3,100)),rank(option(2,0,1)))
 def test_multiset(self):
  self.assertEqual(new_issues(['a'],['a','a','b']),['a','b'])

class CycleSafety(unittest.TestCase):
 def setUp(self):
  self.fixture=test_manual956.ManualBlocks(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
 def op(self):
  return dict(kind='cycle',assignment_id=1,slot_id=21,steps=[dict(assignment_id=1,slot_id=21,target_slot_id=31),dict(assignment_id=2,slot_id=31,target_slot_id=21)])
 def test_bad_step(self):
  op=self.op(); op['steps']=[{}]
  with self.assertRaises(HTTPException): self.fixture.apply(op)
 def test_missing_source(self):
  op=self.op(); op['steps']=op['steps'][1:]
  with self.assertRaises(HTTPException): self.fixture.apply(op)
 def test_partial_block(self):
  self.fixture.base['rows'].pop()
  with self.assertRaises(HTTPException): self.fixture.apply(self.op())
 def test_new_double_issue(self):
  f=self.fixture
  with patch.object(manual70,'evaluate',side_effect=[{'issues':[]},{'issues':['Lớp 1, môn 1: tiết kép 0/1']},{'issues':['Lớp 1, môn 1: tiết kép 0/1']}]):
   with self.assertRaises(HTTPException): manual70.apply(f.c,1,f.base,[self.op()])
