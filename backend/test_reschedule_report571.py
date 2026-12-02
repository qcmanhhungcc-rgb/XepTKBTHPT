import unittest
from fastapi import HTTPException
from reschedule_report571 import compare

class ReportTests(unittest.TestCase):
    def setUp(self):
        self.slots={1:{'session':'Sáng'},2:{'session':'Sáng'},3:{'session':'Chiều'}}
        self.rows=[dict(assignment_id=i,class_id=c,slot_id=s,teacher_id=i,subject_id=i) for i,c,s in [(1,10,1),(2,20,1),(3,10,3)]]
        self.base={'rows':self.rows,'manual_locks':[[2,1]]}
    def test_move(self):
        new=[dict(r,slot_id=2) if r['assignment_id']==1 else r for r in self.rows]
        report=compare(self.base,new,self.slots,[10],'morning')
        self.assertEqual(report['unchanged'],2)
        self.assertEqual(len(report['added']),1)
        self.assertEqual(report['checks']['outside']['required'],2)
    def test_outside_class(self):
        with self.assertRaises(HTTPException): compare(self.base,self.rows[:1]+self.rows[2:],self.slots,[10],'morning')
    def test_outside_session(self):
        with self.assertRaises(HTTPException): compare(self.base,self.rows[:2],self.slots,[10],'morning')
    def test_lock(self):
        with self.assertRaises(HTTPException): compare(self.base,[self.rows[0],self.rows[2]],self.slots,None,'both')
    def test_room_change(self):
        with self.assertRaises(HTTPException): compare(self.base,[dict(r,room_id=9) for r in self.rows],self.slots,[10],'morning')
    def test_no_change(self):
        self.assertEqual(compare(self.base,self.rows,self.slots,None,'both')['removed'],[])
