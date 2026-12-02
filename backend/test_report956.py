import unittest,sqlite3,json,os
from unittest.mock import patch
from group_report956 import valid_groups,resource_key
from report83 import build
class Groups(unittest.TestCase):
 def test_complete_and_incomplete(self):
  c=sqlite3.connect(':memory:');self.addCleanup(c.close);c.row_factory=sqlite3.Row;c.execute('create table slots(id,term_id,session,day,period,activity)');c.executemany('insert into slots values(?,1,\'Chiều\',2,?,\'Chính khóa\')',[(i,i) for i in (1,2,3)])
  for n in (2,3):
   ids=list(range(10,10+n));g=dict(id=1,blocks=1,teacher_id=5,subject_id=6,room_id=None,members=ids)
   rr=[dict(assignment_id=i,class_id=i,teacher_id=5,subject_id=6,room_id=None,slot_id=s,unit=7) for i in ids for s in (1,2,3)]
   with patch('group_report956.specs',return_value=[(g,ids)]):
    v=valid_groups(c,1,{'rows':rr});self.assertEqual(len(v),3*n);self.assertEqual(len({(r['slot_id'],resource_key(r,v)) for r in rr}),3)
    self.assertEqual(valid_groups(c,1,{'rows':rr[:-1]}),{})
    self.assertEqual(valid_groups(c,1,{'rows':rr+[rr[0]]}),{})
if __name__=='__main__':unittest.main()
