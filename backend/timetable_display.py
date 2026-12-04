"""Presentation only: fixed Monday HĐTN teacher and matrix borders."""
import re, unicodedata
from openpyxl.styles import Border, Side

def is_hdtn(value):
    s=unicodedata.normalize('NFD',str(value or '').lower()).replace('đ','d')
    s=re.sub('[^a-z0-9]','', ''.join(x for x in s if not unicodedata.combining(x)))
    return s in ('hdtn','hdtnhn','hdtnh','hoatdongtrainghiem','hoatdongtrainghiemhuongnghiep')

def homerooms(c,pid):
    found={}
    for r in c.execute('''SELECT p.class_id,t.id,t.short_name,t.name,s.name AS subject,s.short_name AS subject_short
      FROM fixed_lessons f JOIN assignments a ON a.id=f.assignment_id JOIN plans p ON p.id=a.plan_id
      JOIN teachers t ON t.id=a.teacher_id JOIN subjects s ON s.id=p.subject_id JOIN slots sl ON sl.id=f.slot_id
      JOIN projects pr ON pr.id=f.project_id WHERE f.project_id=? AND sl.day=2 AND sl.session='Sáng' AND sl.period=1
      AND p.term_id=pr.term_id AND sl.term_id=pr.term_id AND p.periods>0''',(pid,)):
        if is_hdtn(r['subject']) or is_hdtn(r['subject_short']):
            found.setdefault(r['class_id'],{})[r['id']]=r['short_name'] or r['name'].split()[-1]
    return {k:next(iter(v.values())) for k,v in found.items() if len(v)==1}

def matrix_borders(s,start,period_col,style='thin'):
    edge=Side(style=None if style=='none' else style,color='555555')
    dash=Side(style=None if style=='none' else 'dashed',color='777777')
    for row in s.iter_rows(min_row=start):
        p=str(s.cell(row[0].row,period_col).value)
        first=p in ('1','S1','C1'); last=p in ('5','S5','C5')
        for cell in row:
            cell.border=Border(left=edge,right=edge,top=edge if first else dash,bottom=edge if last else dash)
