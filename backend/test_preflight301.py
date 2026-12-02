import unittest, sqlite3
from preflight301 import maximum_matching, check_units

class PreflightTest(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:'); self.c.row_factory=sqlite3.Row
        self.addCleanup(self.c.close)
        for t in ('teachers','classes','rooms','subjects'):
            self.c.execute(f'CREATE TABLE {t}(id INTEGER,name TEXT)')
            self.c.execute(f'INSERT INTO {t} VALUES(1,?)',(t,))
        self.c.execute('CREATE TABLE fixed_lessons(project_id,assignment_id,slot_id,name)')
        self.rules={t:[] for t in ('teacher_rules','class_rules','room_rules','subject_rules')}
    def check(self,aa,units,counts,slots):
        return check_units(self.c,1,aa,units,counts,slots,self.rules,set())
    def row(self,i,session='Sáng'):
        return dict(id=i,code=str(i),class_id=i,teacher_id=1,subject_id=1,room_id=None,session=session,activity='Chính khóa')
    def slots(self,session='Sáng',n=3):
        return {i:dict(id=i,day=2,session=session,period=i,activity='Chính khóa') for i in range(1,n+1)}
    def test_matching(self):
        self.assertEqual(maximum_matching([{1},{1},{2,3}]),2)
    def test_teacher_shortage(self):
        self.assertTrue(any('3/4' in x for x in self.check({1:self.row(1),2:self.row(2)},[[1],[2]],[2,2],self.slots())))
    def test_shared_teacher(self):
        self.assertEqual(self.check({1:self.row(1),2:self.row(2)},[[1,2]],[3],self.slots()),[])
    def test_incomplete_afternoon(self):
        self.assertTrue(any('C1–C3' in x for x in self.check({1:self.row(1,'Chiều')},[[1]],[3],self.slots('Chiều',2))))
    def test_complete_afternoon(self):
        self.assertEqual(self.check({1:self.row(1,'Chiều')},[[1]],[3],self.slots('Chiều')),[])
    def test_fixed_conflict(self):
        self.c.executemany('INSERT INTO fixed_lessons VALUES(1,?,1,?)',[(1,'A'),(2,'B')])
        self.assertTrue(any('trùng vị trí' in x for x in self.check({1:self.row(1),2:self.row(2)},[[1],[2]],[1,1],self.slots())))
    def test_blocked_fixed(self):
        self.c.execute("INSERT INTO fixed_lessons VALUES(1,1,1,'A')")
        self.rules['teacher_rules'].append(dict(target_id=1,slot_id=1,kind='Cấm tiết'))
        self.assertTrue(any('Tiết cố định' in x for x in self.check({1:self.row(1)},[[1]],[1],self.slots())))
