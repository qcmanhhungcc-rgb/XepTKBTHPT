import json,re
from copy import copy
from openpyxl.utils import get_column_letter
from openpyxl.styles import PatternFill,Border,Side
from fastapi import HTTPException

def settings(raw):
 try:
  p=json.loads(raw); assert isinstance(p,dict)
  if not p:return {}
  assert p['font'] in ('Times New Roman','Arial','Calibri')
  assert p['paper'] in ('A3','A4') and p['orientation'] in ('landscape','portrait')
  assert p['content'] in ('both','subject','other')
  for k,lo,hi in [('size',8,16),('width',8,40),('height',12,80)]:assert type(p[k]) in (int,float) and lo<=p[k]<=hi
  assert re.fullmatch('[0-9a-fA-F]{6}',p['color']) and p['border'] in ('thin','medium','none')
  return p
 except (ValueError,TypeError,KeyError,AssertionError):raise HTTPException(422,'Thiết lập mẫu xuất không hợp lệ')

def apply(w,p):
 if not p:return
 for s in w:
  if not (s.title=='PCGD' or s.title.startswith(('TKB_LOP_','TKB_GV_'))):continue
  matrix=s.title!='PCGD'
  for row in s:
   for c in row:
    if c.row<5:continue
    f=copy(c.font);f.name=p['font'];f.sz=p['size'];c.font=f
    if c.row==5:
     c.fill=PatternFill('solid',fgColor=p['color']);f=copy(c.font);f.color='FFFFFF';c.font=f
    elif matrix and c.column>2 and isinstance(c.value,str) and p['content']!='both':
     c.value='\n'.join((v.split(' - ',1)[0] if p['content']=='subject' else v.split(' - ',1)[-1]) for v in c.value.split('\n'))
    if c.row>=5:
     edge=Side(style=None if p['border']=='none' else p['border'],color='777777');c.border=Border(left=edge,right=edge,top=edge,bottom=edge)
   if row[0].row>5:s.row_dimensions[row[0].row].height=p['height']
  if matrix:
   for i in range(3,s.max_column+1):s.column_dimensions[get_column_letter(i)].width=p['width']
  s.page_setup.orientation=p['orientation'];s.page_setup.paperSize=s.PAPERSIZE_A3 if p['paper']=='A3' else s.PAPERSIZE_A4
