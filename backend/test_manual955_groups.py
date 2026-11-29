import unittest
from unittest.mock import patch
from fastapi import HTTPException
import manual70
from test_manual956 import ManualBlocks
class Groups(ManualBlocks):
 def setUp(self):
  super().setUp()
  for r in self.base['rows']: r['unit']=r['assignment_id']
  self.base['rows'] += [dict(assignment_id=3,slot_id=20+p,class_id=2,teacher_id=1,unit=1) for p in (1,2,3)]
 def test_swap(self):
  r=self.apply(dict(kind='move',assignment_id=1,slot_id=22,target_slot_id=33)); self.assertEqual([x['slot_id'] for x in r['rows']],[31,32,33,21,22,23,31,32,33])
 def test_cycle(self):
  r=self.apply(dict(kind='cycle',assignment_id=1,slot_id=22,steps=[dict(assignment_id=3,slot_id=21,target_slot_id=31),dict(assignment_id=2,slot_id=31,target_slot_id=21)])); self.assertEqual([x['slot_id'] for x in r['rows']],[31,32,33,21,22,23,31,32,33])
 def test_lock_remove(self):
  r=self.apply(dict(kind='lock',assignment_id=3,slot_id=22)); self.assertEqual(len(r['manual_locks']),6)
  with patch.object(manual70,'evaluate',return_value={'issues':[]}):
   with self.assertRaises(HTTPException): manual70.apply(self.c,1,r,[dict(kind='remove',assignment_id=1,slot_id=21)])
   r=manual70.apply(self.c,1,r,[dict(kind='unlock',assignment_id=1,slot_id=21),dict(kind='remove',assignment_id=3,slot_id=22)])
  self.assertEqual(len(r['rows']),3); self.assertFalse(r['manual_locks'])
 def test_fixed(self):
  self.c.execute('INSERT INTO fixed_lessons VALUES(1,3,23)')
  with self.assertRaises(HTTPException): self.apply(dict(kind='move',assignment_id=1,slot_id=21,target_slot_id=31))
 def test_partial(self):
  self.base['rows'].pop()
  with self.assertRaises(HTTPException): self.apply(dict(kind='remove',assignment_id=1,slot_id=21))
if __name__=='__main__': unittest.main()
