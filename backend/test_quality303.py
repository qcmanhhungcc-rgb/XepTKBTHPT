import unittest
from contextlib import closing
import sqlite3
import json
import optimization as o

class Quality303Test(unittest.TestCase):
 def test_defaults(self):
  self.assertEqual([o.DEFAULT[k] for k in ('teacher_compact','teacher_compact_week','subject_spread','position','teacher_spread','class_compact')],[100,80,90,60,70,100])
 def test_implicit(self):
  self.assertEqual(o.quality_config({},o.DEFAULT,'teacher')['compact_week']['weight'],8000)
 def test_zero(self):
  self.assertNotIn('compact',o.quality_config({},dict(o.DEFAULT,teacher_compact=0),'teacher'))
 def test_hard(self):
  r={'mode':'hard','weight':50,'value':0}
  self.assertEqual(o.quality_config({'max_gap_week':r},dict(o.DEFAULT,teacher=0),'teacher')['max_gap_week'],r)
 def test_explicit(self):
  self.assertEqual(o.quality_config({'compact':{'mode':'soft','weight':5}},o.DEFAULT,'teacher')['compact']['weight'],50000)
 def test_old_profile(self):
  with closing(sqlite3.connect(':memory:')) as c:
   o.load(c,1)
   w=dict.fromkeys(o.KEYS,100)
   c.execute('INSERT INTO optimization_profiles VALUES (?,?)',(1,json.dumps({'preset':'balanced','weights':w})))
   self.assertEqual(o.load(c,1),{'preset':'custom','weights':w})
