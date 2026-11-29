import unittest,tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import main
class CopyTest(unittest.TestCase):
 def test_copy(self):
  with tempfile.TemporaryDirectory() as d:
   main.DB=Path(d)/'test.sqlite3';main.init();c=TestClient(main.app)
   def add(t,code,**kw):
    r=c.post('/api/'+t,json=dict(code=code,name=code,**kw));self.assertEqual(r.status_code,201,r.text);return r.json()['id']
   school=add('schools','S');year=add('years','Y',school_id=school);term=add('terms','T',year_id=year);p=add('projects','P',term_id=term)
   s=add('slots','S1',term_id=term,day=2,session='Sáng',period=1);s2=add('slots','S2',term_id=term,day=2,session='Sáng',period=2)
   for typ,table,kw in [('classes','class_rules',dict(grade=10,size=40,session='Sáng')),('teachers','teacher_rules',{}),('subjects','subject_rules',{}),('rooms','room_rules',dict(kind='Thực hành',capacity=40))]:
    a=add(typ,'A',**kw);b=add(typ,'B',**kw);z=add(typ,'Z',**kw)
    def save(i,slot,state):
     r=c.put(f'/api/rule-matrix/{p}/{typ}/{i}',json={'changes':[dict(slot_id=slot,state=state,weight=73)]});self.assertEqual(r.status_code,200,r.text)
    save(a,s,'prefer');save(b,s2,'blocked')
    url=f'/api/rule-matrix/{p}/{typ}/{a}/copy'
    self.assertEqual(c.post(url,json={'ids':[b,999]}).status_code,422)
    r=c.post(url,json={'ids':[b,z]});self.assertEqual(r.status_code,200,r.text)
    rows=c.get('/api/'+table).json();self.assertEqual(len(rows),4);self.assertTrue(any(x['target_id']==b and x['weight']==73 for x in rows))
    r=c.post(url,json={'ids':[b,z],'policy':'replace'});self.assertEqual(r.status_code,200,r.text);self.assertEqual(len(c.get('/api/'+table).json()),3)
