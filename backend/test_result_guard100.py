import sqlite3
import unittest
from fastapi import HTTPException
from result_guard943 import validate
from unittest.mock import patch

class ResultGuardTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:'); self.c.row_factory=sqlite3.Row
        self.addCleanup(self.c.close)
        self.c.executescript('''CREATE TABLE projects(id,term_id); INSERT INTO projects VALUES(1,1);
        CREATE TABLE plans(id,term_id,class_id,subject_id,session,activity,periods);
        CREATE TABLE assignments(id,plan_id,teacher_id,room_id,periods);
        CREATE TABLE slots(id,term_id,name,session,activity,day,period);
        CREATE TABLE class_activities(project_id,class_id,slot_id);
        CREATE TABLE fixed_lessons(project_id,assignment_id,slot_id,id);
        INSERT INTO plans VALUES(1,1,1,1,'Sáng','Chính khóa',2);
        INSERT INTO assignments VALUES(21,1,1,NULL,1);''')
        for t in ('class_rules','teacher_rules','subject_rules','room_rules'):
            self.c.execute(f'CREATE TABLE {t}(project_id,kind,target_id,slot_id)')
        for i in range(1,7):
            self.c.execute('INSERT INTO slots VALUES(?,1,?, ?,\'Linh hoạt\',?,?)',(i,str(i),'Sáng' if i<=3 else 'Chiều',i if i<=3 else 2,i if i<=3 else i-3))
        mock=patch('groups954.issues',return_value=[]); mock.start(); self.addCleanup(mock.stop)
    def check(self, pairs, scope='both'):
        rows=[dict(assignment_id=i,slot_id=s,class_id=1,subject_id=1,teacher_id=1 if i==21 else 2,room_id=None) for i,s in pairs]
        validate(self.c,1,dict(rows=rows,session_scope=scope,afternoon_unit='block3'))
    def test_single_teacher_increased(self): self.check([(21,1),(21,2)])
    def test_single_teacher_decreased(self):
        self.c.execute('UPDATE assignments SET periods=3'); self.check([(21,1),(21,2)],'morning')
    def test_missing_and_extra_rejected(self):
        for slots in ([1],[1,2,3]):
            with self.assertRaises(HTTPException): self.check([(21,s) for s in slots])
    def test_afternoon_expansion(self):
        self.c.execute("UPDATE plans SET session='Chiều',periods=1")
        self.c.execute('UPDATE assignments SET periods=2'); self.check([(21,s) for s in (4,5,6)],'afternoon')
    def test_zero_plan(self):
        self.c.execute('UPDATE plans SET periods=0'); self.check([])
        with self.assertRaises(HTTPException): self.check([(21,1)])
    def test_multiple_teachers_explicit_split(self):
        self.c.execute('INSERT INTO assignments VALUES(304,1,2,NULL,1)'); self.check([(21,1),(304,2)])
        with self.assertRaises(HTTPException): self.check([(21,1),(21,2)])
