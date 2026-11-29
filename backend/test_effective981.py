import unittest
from afternoon955 import effective, expanded

class Effective981(unittest.TestCase):
 def test_single_teacher_tracks_plan(self):
  for n in (0,1,4):
   original={'id':1,'periods':2,'session':'Sáng'}
   rows=effective({'periods':n},[original])
   self.assertEqual(sum(r['periods'] for r in rows),n)
   self.assertEqual(original['periods'],2)
 def test_multiple_teachers_preserve_split(self):
  rows=[{'id':1,'periods':2},{'id':2,'periods':1}]
  self.assertEqual(effective({'periods':4},rows),rows)
  self.assertEqual(sum(r['periods'] for r in effective({'periods':4},rows)),3)
 def test_afternoon_expansion(self):
  row={'periods':2,'session':'Chiều'}
  self.assertEqual(expanded(row)['periods'],6)
  self.assertEqual(row['periods'],2)
  self.assertEqual(expanded({'periods':2,'session':'Sáng'})['periods'],2)
