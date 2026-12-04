import unittest
from openpyxl import load_workbook
import main
import test_alpha5_final as base
from export80 import build, workbook
from export81 import generate
from timetable_display import homerooms

class DisplayTests(unittest.TestCase):
    setUp=base.ComparisonIntegrationTests.setUp
    add=base.ComparisonIntegrationTests.add
    def test_five_rows_and_vnedu(self):
        with main.db() as c:
            c.execute("UPDATE slots SET session='Chiều',name='C1'")
            data=build(c,self.pid,'a',session='Chiều')
            self.assertEqual([r[2] for r in data['tables'][0]['rows']],list(range(1,6)))
            self.assertEqual(data['count'],1)
            self.assertEqual(load_workbook(workbook(data)).worksheets[0]['D4'].border.bottom.style,'dashed')
            book=load_workbook(generate(c,self.pid,'a',{'lop_c','vnedu'}))
            self.assertEqual(book['TKB_LOP_C'].max_row,10)
            self.assertEqual(book['TKB_LOP_C']['C7'].border.bottom.style,'dashed')
            self.assertEqual(book['TKB_LOP_C']['C10'].border.bottom.style,'thin')
    def test_fixed_hdtn(self):
        with main.db() as c:
            c.execute("UPDATE subjects SET name='Hoạt động trải nghiệm, hướng nghiệp',short_name='HĐTN'")
            aid=c.execute('SELECT id FROM assignments').fetchone()[0]
            sid=c.execute('SELECT id FROM slots').fetchone()[0]
            cid=c.execute('SELECT id FROM classes').fetchone()[0]
        self.add('fixed_lessons','F',project_id=self.pid,assignment_id=aid,slot_id=sid)
        with main.db() as c:
            self.assertEqual(homerooms(c,self.pid),{cid:'GV'})
            self.assertEqual(build(c,self.pid,'a')['tables'][0]['headers'][-1],'10A1\n(GV)')
            self.assertEqual(load_workbook(generate(c,self.pid,'a',{'lop_s'}))['TKB_LOP_S']['C5'].value,'10A1\n(GV)')
