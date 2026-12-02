import unittest
from fastapi import HTTPException
from reschedule507 import mutable, pin, verify

class Model:
    def __init__(self): self.constraints=[]
    def Add(self, expression): self.constraints.append(expression)

class Variable:
    def __init__(self, name): self.name=name
    def __eq__(self, value): return self.name,value

class RescheduleTests(unittest.TestCase):
    def setUp(self):
        self.aa={1:{'class_id':10},2:{'class_id':20}}
        self.slots={1:{'session':'Sáng'},2:{'session':'Chiều'}}
        self.base={'rows':[{'assignment_id':2,'slot_id':1}]}
    def test_scope(self):
        self.assertTrue(mutable(self.aa[1],self.slots[1],[10],'morning'))
        self.assertFalse(mutable(self.aa[1],self.slots[2],[10],'morning'))
        self.assertFalse(mutable(self.aa[2],self.slots[1],[10],'both'))
    def test_pin_present_and_absent(self):
        m=Model(); x={(0,1):Variable('a'),(0,2):Variable('b'),(1,1):Variable('c')}
        required=pin(m,x,[[2],[1]],self.aa,self.slots,self.base,[10],'both')
        self.assertEqual(m.constraints,[('a',1),('b',0)])
        self.assertEqual(required,{(2,1)})
    def test_missing_candidate(self):
        with self.assertRaises(HTTPException): pin(Model(),{},[[2]],self.aa,self.slots,self.base,[10],'both')
    def test_shared_unit_pinned(self):
        m=Model(); pin(m,{(0,1):Variable('a')},[[1,2]],self.aa,self.slots,self.base,[10],'both')
        self.assertEqual(m.constraints,[('a',1)])
    def test_verify_preserved(self):
        verify(self.base['rows'],self.aa,self.slots,[10],'both',{(2,1)})
    def test_verify_removed(self):
        with self.assertRaises(HTTPException): verify([],self.aa,self.slots,[10],'both',{(2,1)})
    def test_verify_added(self):
        with self.assertRaises(HTTPException): verify(self.base['rows'],self.aa,self.slots,[10],'both',set())
    def test_manual_lock_inside_scope(self):
        m=Model(); self.base['manual_locks']=[[2,1]]
        pin(m,{(0,1):Variable('a')},[[2]],self.aa,self.slots,self.base,None,'both')
        self.assertEqual(m.constraints,[('a',1)])
    def test_stale_lock(self):
        self.base['manual_locks']=[[1,1]]
        with self.assertRaises(HTTPException): pin(Model(),{},[[2]],self.aa,self.slots,self.base,None,'both')
