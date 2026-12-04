import unittest, io
from openpyxl import load_workbook
from quality_export import workbook, improvement

class ExportTests(unittest.TestCase):
 def test_percentage(self):
  self.assertEqual(improvement(10,2),.8)
  self.assertIsNone(improvement(0,2))
  self.assertIsNone(improvement(10,None))
 def test_workbook(self):
  from quality_dashboard import summarize
  q=dict(scope=None,expected=0,actual=0,issues=['=1+1'],fixed_ok=0,fixed_total=0,advanced={'details':[]},teacher_quality=dict(teachers=[],active_teachers=0,total_single_sessions=0,total_gaps=0),class_quality=dict(classes=[],active_classes=0,total_gaps=0),subject_quality=dict(subjects=[],required_double_periods=0,missing_double_periods=0,unexpected_double_periods=0))
  q['dashboard']=summarize(q)
  w=workbook([dict(id='a',name='=2+2',quality=q)],{})
  b=io.BytesIO();w.save(b);b.seek(0);w=load_workbook(b)
  self.assertEqual(len(w.sheetnames),7)
  self.assertEqual(w['01_Tong_quan']['A2'].data_type,'s')
  self.assertEqual(w['05_Rang_buoc']['D2'].data_type,'s')
  self.assertEqual(w['02_Giao_vien'].freeze_panes,'A2')
