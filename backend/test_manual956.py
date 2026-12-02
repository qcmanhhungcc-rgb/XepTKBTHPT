import sqlite3, unittest
from unittest.mock import patch
from fastapi import HTTPException
import manual70
class ManualBlocks(unittest.TestCase):
 def setUp(self):
  self.c=sqlite3.connect(':memory:'); self.c.row_factory=sqlite3.Row
  self.addCleanup(self.c.close)
  self.c.executescript('CREATE TABLE projects(id,term_id); INSERT INTO projects VALUES(1,1); CREATE TABLE slots(id,term_id,day,session,period); CREATE TABLE fixed_lessons(project_id,assignment_id,slot_id);')
  self.c.executemany('INSERT INTO slots VALUES(?,1,?,?,?)',[(d*10+p,d,'Chiều',p) for d in (2,3) for p in (1,2,3,4,5)]+[(1,2,'Sáng',1)])
  self.base={'afternoon_unit':'block3','rows':[dict(assignment_id=a,slot_id=d*10+p,class_id=1,teacher_id=a) for a,d in ((1,2),(2,3)) for p in (1,2,3)]}
 def apply(self,op):
  with patch.object(manual70,'evaluate',return_value={'issues':[]}): return manual70.apply(self.c,1,self.base,[op])
 def test_swap(self):
  r=self.apply(dict(kind='move',assignment_id=1,slot_id=22,target_slot_id=33)); self.assertEqual([x['slot_id'] for x in r['rows']],[31,32,33,21,22,23])
 def test_cycle(self):
  r=self.apply(dict(kind='cycle',assignment_id=1,slot_id=22,steps=[dict(assignment_id=1,slot_id=21,target_slot_id=31),dict(assignment_id=2,slot_id=31,target_slot_id=21)])); self.assertEqual([x['slot_id'] for x in r['rows']],[31,32,33,21,22,23])
 def test_lock_remove(self):
  r=self.apply(dict(kind='lock',assignment_id=1,slot_id=22)); self.assertEqual(r['manual_locks'],[[1,21],[1,22],[1,23]])
  r=self.apply(dict(kind='remove',assignment_id=1,slot_id=22)); self.assertEqual(len(r['rows']),3)
 def test_invalid(self):
  for t in (1,34,22):
   with self.assertRaises(HTTPException): self.apply(dict(kind='move',assignment_id=1,slot_id=21,target_slot_id=t))
 def test_fixed(self):
  self.c.execute('INSERT INTO fixed_lessons VALUES(1,1,23)')
  with self.assertRaises(HTTPException): self.apply(dict(kind='move',assignment_id=1,slot_id=21,target_slot_id=31))
if __name__=='__main__': unittest.main()
