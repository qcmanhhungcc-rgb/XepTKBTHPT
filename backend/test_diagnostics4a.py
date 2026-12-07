import sqlite3
import threading
import unittest
from diagnostics4a import analyze

class Diagnostics4A(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:')
        self.c.executescript('''
        CREATE TABLE projects(id,term_id); INSERT INTO projects VALUES(1,1);
        CREATE TABLE classes(id,name); INSERT INTO classes VALUES(1,'A'),(2,'B');
        CREATE TABLE teachers(id,name); INSERT INTO teachers VALUES(1,'GV');
        CREATE TABLE subjects(id,name); INSERT INTO subjects VALUES(1,'Toán');
        CREATE TABLE rooms(id,name);
        CREATE TABLE plans(id,term_id,class_id,subject_id,periods,session);
        INSERT INTO plans VALUES(1,1,1,1,1,'Sáng'),(2,1,2,1,1,'Sáng');
        CREATE TABLE assignments(id,plan_id,teacher_id,room_id,periods);
        INSERT INTO assignments VALUES(1,1,1,NULL,1),(2,2,1,NULL,1);
        CREATE TABLE slots(id,term_id,session,activity,name);
        INSERT INTO slots VALUES(9,1,'Sáng','Linh hoạt','T3 S5');
        CREATE TABLE fixed_lessons(id,project_id,assignment_id,slot_id);
        ''')
        for t in ('teacher_rules','class_rules','subject_rules','room_rules'):
            self.c.execute('CREATE TABLE '+t+'(id,project_id,target_id,slot_id,kind)')
        self.c.execute("INSERT INTO teacher_rules VALUES(7,1,1,9,'Cấm tiết')")
        self.c.commit()
    def tearDown(self): self.c.close()
    def solve(self,c,pid,seconds,class_ids,**kw):
        blocked=c.execute('SELECT COUNT(*) FROM teacher_rules').fetchone()[0]
        c.execute('DELETE FROM plans') # trial writes must not leak
        if blocked and len(class_ids)==2: return {'status':'INFEASIBLE'}
        return {'status':'FEASIBLE','rows':[{} for _ in class_ids]}
    def test_alternative_and_isolation(self):
        r=analyze(self.c,1,class_ids=[1,2],solve_fn=self.solve)
        self.assertTrue(r['subset_minimal_proven'])
        a=r['alternatives'][0]
        self.assertTrue(a['minimal_proven']); self.assertTrue(a['full_scope_feasible'])
        self.assertEqual(a['removed'][0]['id'],7)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM plans').fetchone()[0],2)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM teacher_rules').fetchone()[0],1)
    def test_budget(self):
        r=analyze(self.c,1,budget=1,class_ids=[1,2],solve_fn=self.solve)
        self.assertEqual(r['state'],'budget'); self.assertEqual(len(r['tests']),1)
        self.assertFalse(r['subset_minimal_proven'])
    def test_cancel(self):
        stop=threading.Event(); stop.set()
        r=analyze(self.c,1,stop=stop,class_ids=[1,2],solve_fn=self.solve)
        self.assertEqual(r['state'],'cancelled'); self.assertFalse(r['tests'])
    def test_unknown_and_wrong_count(self):
        for result,status in [({'status':'UNKNOWN'},'UNKNOWN'),({'status':'FEASIBLE','rows':[]},'ERROR')]:
            r=analyze(self.c,1,solve_fn=lambda *a,**k:result)
            self.assertEqual(r['baseline'],status); self.assertFalse(r['alternatives'])
    def test_invalid_scope(self):
        with self.assertRaises(ValueError): analyze(self.c,1,[99],solve_fn=self.solve)

    def test_whole_scope(self):
        def solve(c,pid,seconds,class_ids,**kw):
            self.assertIsNone(class_ids)
            return self.solve(c,pid,seconds,[1,2],**kw)
        r=analyze(self.c,1,solve_fn=solve)
        self.assertFalse(r["subset_minimal_proven"])
        self.assertTrue(r["alternatives"][0]["full_scope_feasible"])
