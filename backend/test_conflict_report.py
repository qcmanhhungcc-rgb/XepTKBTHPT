import sqlite3
import unittest
from conflict_report import names, entity, resource_label

class ReportTests(unittest.TestCase):
    def test_names(self):
        with sqlite3.connect(':memory:') as c:
            for t in ('teachers','classes','subjects','rooms'):
                c.execute('CREATE TABLE '+t+'(id INTEGER,name TEXT)')
                c.execute('INSERT INTO '+t+' VALUES(1,?)',('Tên '+t,))
            catalog=names(c)
            self.assertEqual(entity(catalog,'teachers',1),'Tên teachers')
            self.assertEqual(entity(catalog,'teachers',2),'#2')
    def test_slot(self):
        self.assertEqual(resource_label({'rooms':{2:'Tin học'}},{7:{'day':3,'session':'Sáng','period':2}},'room_rules',2,7),'Không trùng phòng Tin học – Thứ 3, Sáng, tiết 2')
