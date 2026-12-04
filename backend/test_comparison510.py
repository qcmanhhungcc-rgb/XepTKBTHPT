import unittest
from comparison510 import compare

class ComparisonTests(unittest.TestCase):
 def item(self,i,pen=0,issues=(),scope=None,slot=1,actual=1):
  return ({'id':i}, {'class_ids':scope,'rows':[{'assignment_id':1,'slot_id':slot}]},dict(advanced={'details':[]},position_cost=pen,issues=issues,actual=actual,expected=1,fixed_ok=0,fixed_total=0,teachers=[],classes=[]))
 def test_invalid_excluded(self):
  self.assertEqual(compare([self.item('a',-10,['error']),self.item('b')])['recommended_ids'],['b'])
 def test_scope(self):
  self.assertFalse(compare([self.item('a',scope=[1]),self.item('b',scope=[2])])['comparable'])
 def test_order_and_tie(self):
  self.assertEqual(compare([self.item('a',scope=[1,2]),self.item('b',scope=[2,1])])['recommended_ids'],['a','b'])
 def test_difference(self):
  r=compare([self.item('a'),self.item('b',slot=2)])['rows'][1]
  self.assertEqual((r['removed'],r['added']),(1,1))
 def test_missing(self):
  self.assertEqual(compare([self.item('a',actual=0),self.item('b',actual=0)])['recommended_ids'],[])
 def test_detail_and_mixed(self):
  a,b=self.item('a'),self.item('b')
  for item, single,gaps in [(a,2,0),(b,0,1)]:
   item[2]['teacher_quality']={'teachers':[dict(id=1,single_sessions=single,gaps=gaps,daily_range=1,overload_sessions=None,overload_limit=None)]}
  r=compare([a,b])['rows'][1]
  self.assertEqual(r['metrics']['single'],0)
  self.assertEqual(r['teacher_changes'][0]['status'],'mixed')
  self.assertIsNone(r['teacher_changes'][0]['delta']['overload_sessions'])
 def test_plan_mismatch(self):
  a,b=self.item('a'),self.item('b')
  a[2]['class_quality']={'classes':[dict(missing=1,extra=1)]}
  self.assertEqual(compare([a,b])['recommended_ids'],['b'])
 def test_scope_no_changes(self):
  self.assertEqual(compare([self.item('a',scope=[1]),self.item('b',scope=[2])])['rows'][1]['teacher_changes'],[])
