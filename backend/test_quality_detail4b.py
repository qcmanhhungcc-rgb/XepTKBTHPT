import unittest
from collections import Counter
from teacher_quality504 import describe
from quality_detail4b import enrich

class DetailTests(unittest.TestCase):
    def test_load(self):
        r=describe({(2,'Sáng'):{1,3},(3,'Chiều'):{1,2,3,4}})
        self.assertEqual(r['daily_variance'],1)
        self.assertEqual(r['session_load'][0]['gaps'],1)
        self.assertIsNone(describe({})['daily_variance'])
    def test_threshold(self):
        q={'scope':[1],'teacher_quality':{'teachers':[dict(id=i,**describe({(2,'Sáng'):{1,2,3,4,5}})) for i in (1,2)]},'class_quality':{'classes':[]}}
        enrich(q,{1:{'avoid_overload':{'mode':'soft','value':3}}},{},{},Counter())
        a,b=q['teacher_quality']['teachers']
        self.assertEqual((a['overload_sessions'],a['overload_periods']),(1,2))
        self.assertTrue(a['overload_scope_partial'])
        self.assertIsNone(b['overload_periods'])
    def test_plan_errors_do_not_cancel(self):
        q={'scope':None,'teacher_quality':{'teachers':[]},'class_quality':{'classes':[{'id':1}]}}
        enrich(q,{}, {1:{'class_id':1,'periods':3},2:{'class_id':1,'periods':3}}, {1:{'plan_id':1},2:{'plan_id':2}},Counter({1:2,2:4}))
        r=q['class_quality']['classes'][0]
        self.assertEqual((r['expected'],r['actual'],r['missing'],r['extra']),(6,6,1,1))
