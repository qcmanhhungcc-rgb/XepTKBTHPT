import io,json,re
from collections import defaultdict
from timetable_display import homerooms,matrix_borders
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.pagebreak import Break

def build(c,pid,rid,view='classes',entity=0,group=0,session='all',activity='all',title='',effective='',layout='matrix'):
 p=c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()
 if not p: raise HTTPException(404,'Không tìm thấy phương án')
 if not c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone(): raise HTTPException(404,'Chưa có TKB đã lưu')
 run=c.execute('SELECT result,created FROM solver_runs WHERE id=? AND project_id=?',(rid,pid)).fetchone()
 if not run: raise HTTPException(404,'Không tìm thấy phiên bản TKB')
 d=json.loads(run['result']); maps={k:{r['id']:dict(r) for r in c.execute('SELECT * FROM '+k)} for k in ('classes','teachers','subjects','slots','activities','departments')}
 assignments={r['id']:dict(r) for r in c.execute('SELECT a.id,p.activity,p.term_id,p.class_id,p.subject_id,a.teacher_id FROM assignments a JOIN plans p ON p.id=a.plan_id')}
 from group_report956 import valid_groups,resource_key
 valid=valid_groups(c,p['term_id'],d)
 warnings=[]; rows=[]; seen=set(); teacher_slots={}; class_slots=set()
 if d.get('session_scope') in ('morning','afternoon'): warnings.append('Phiên bản chỉ xếp một buổi, không phải lịch đủ hai buổi.')
 if d.get('class_ids') is not None: warnings.append('Đây là kết quả xếp thử, không phải TKB toàn trường.')
 for r in d.get('rows',[]):
  s=maps['slots'].get(r.get('slot_id')); a=assignments.get(r.get('assignment_id')); cl=maps['classes'].get(r.get('class_id')); t=maps['teachers'].get(r.get('teacher_id')); sub=maps['subjects'].get(r.get('subject_id'))
  if not all((s,a,cl,t,sub)) or s['term_id']!=p['term_id'] or a['term_id']!=p['term_id'] or s['activity']=='Không sử dụng' or any(a[k]!=r.get(k) for k in ('class_id','subject_id','teacher_id')):
   warnings.append('Tiết không còn khớp danh mục/phân công: '+str(r.get('assignment_id'))); continue
  ck=(cl['id'],s['id']); tk=(t['id'],s['id']); unit=resource_key(r,valid)
  if ck in class_slots: warnings.append('Trùng tiết lớp '+cl['name']+' – '+s['name'])
  class_slots.add(ck)
  if tk in teacher_slots and teacher_slots[tk]!=unit: warnings.append('Trùng tiết GV '+t['name']+' – '+s['name'])
  teacher_slots[tk]=unit
  if session!='all' and s['session']!=session or activity!='all' and a['activity']!=activity: continue
  if view=='classes' and (entity and cl['id']!=entity or group and cl['grade']!=group): continue
  if view=='teachers' and (entity and t['id']!=entity or group and t['department_id']!=group): continue
  if layout=='vnedu' and not sub.get('vnedu'): warnings.append('Chưa khai báo tên vnEdu: '+sub['name'])
  rows.append(dict(class_id=cl['id'],teacher_id=t['id'],day=s['day'],session=s['session'],period=s['period'],subject=sub['short_name'] or sub['name'],vnedu=sub.get('vnedu') or sub['name'],teacher=t['short_name'] or t['name'],teacher_full=t['name'],class_name=cl['name'],activity=a['activity'],group_id=valid.get((r['assignment_id'],s['id']))))
 if view=='classes' and layout!='vnedu' and activity=='all':
  from activities import scheduled
  for a in scheduled(c,pid,d):
   cl=maps['classes'].get(a['class_id'])
   if not cl or (entity and cl['id']!=entity) or (group and cl['grade']!=group) or (session!='all' and a['session']!=session): continue
   rows.append(dict(class_id=cl['id'],day=a['day'],session=a['session'],period=a['period'],subject=a['activity_name'],teacher='',activity_color=a['color']))
 field='class_id' if view=='classes' else 'teacher_id'; ids=sorted({r[field] for r in rows},key=lambda i:maps[view][i]['name'])
 if not rows: warnings.append('Không có tiết phù hợp bộ lọc.')
 sessions=['Sáng','Chiều'] if session=='all' else [session]; available={'morning':['Sáng'],'afternoon':['Chiều']}.get(d.get('session_scope'),['Sáng','Chiều']); sessions=[b for b in sessions if b in available]; periods=lambda b: range(1,6); days=sorted({s['day'] for s in maps['slots'].values() if s['term_id']==p['term_id'] and s['activity']!='Không sử dụng' and s['session'] in sessions}); positions=[(d,b,n) for d in days for b in sessions for n in periods(b)]
 cn=homerooms(c,pid) if view=='classes' and layout!='vnedu' else {}
 tables=[]
 def cell(rr):
  if view=='teachers':
   grouped=defaultdict(list); lines=[]
   for r in rr:
    if r['group_id'] is not None: grouped[r['group_id'],r['subject']].append(r['class_name'])
    else: lines.append(r['subject']+' – '+r['class_name'])
   lines.extend(sub+' – '+ '+'.join(dict.fromkeys(names)) for (_,sub),names in grouped.items())
   return '\n'.join(dict.fromkeys(lines))
  return '\n'.join(dict.fromkeys(r['subject']+(' – '+r['teacher'] if r['teacher'] else '') for r in rr))
 idx=defaultdict(list)
 for r in rows: idx[(r[field],r['day'],r['session'],r['period'])].append(r)
 if layout=='individual':
  for i in ids: tables.append(dict(name=maps[view][i]['name'],headers=['Buổi / Tiết']+['CN' if d==8 else 'T'+str(d) for d in days],rows=[[b+' '+str(n)]+[cell(idx[i,d,b,n]) for d in days] for b in sessions for n in periods(b)]))
 elif layout=='vnedu':
  tables=[dict(name='Dữ liệu vnEdu tham khảo',headers=['Lớp','Thứ','Buổi','Tiết','Môn học','Giáo viên'],rows=[[r['class_name'],r['day'],r['session'],r['period'],r['vnedu'],r['teacher_full']] for r in sorted(rows,key=lambda r:(r['class_name'],r['day'],r['session'],r['period']))])]
 else:
  tables=[dict(name='Toàn trường' if not entity else maps[view][entity]['name'],headers=['Thứ','Buổi','Tiết']+[maps[view][i]['name']+('\n('+cn[i]+')' if i in cn else '') for i in ids],rows=[[('CN' if d==8 else 'T'+str(d)),b,n]+[cell(idx[i,d,b,n]) for i in ids] for d,b,n in positions])]
 if view=='classes' and layout!='vnedu':
  for j,t in enumerate(tables):
   colors={}
   if layout=='individual':
    for ri,(b,n) in enumerate(((b,n) for b in sessions for n in periods(b)),4):
     for ci,day in enumerate(days,2):
      for r in idx[ids[j],day,b,n]:
       if r.get('activity_color'): colors[f'{ri}:{ci}']=r['activity_color']
   else:
    for ri,(day,b,n) in enumerate(positions,4):
     for ci,i in enumerate(ids,4):
      for r in idx[i,day,b,n]:
       if r.get('activity_color'): colors[f'{ri}:{ci}']=r['activity_color']
   t['activity_colors']=colors
 return dict(title=title.strip() or 'THỜI KHÓA BIỂU',effective=effective or p['effective'] or '',version=d.get('name') or run['created'],count=len(rows),warnings=list(dict.fromkeys(warnings)),tables=tables)

def workbook(data):
 w=Workbook(); w.remove(w.active)
 for j,t in enumerate(data['tables']):
  name=re.sub(r'[\\/*?:\[\]]','_',t['name'])[:25] or 'TKB'; s=w.create_sheet(f'{j+1}-{name}'[:31]); n=len(t['headers']); s.append([data['title']+' – '+t['name']]); s.merge_cells(start_row=1,start_column=1,end_row=1,end_column=n); s.append(['Áp dụng: '+data['effective']+' | '+data['version']]); s.merge_cells(start_row=2,start_column=1,end_row=2,end_column=n); s.append(t['headers']);
  for row in t['rows']: s.append(row)
  for row in s:
   for cell in row:
    if cell.data_type=='f': cell.data_type='s'
    cell.font=Font(name='Times New Roman',size=11,bold=cell.row<=3,color='FFFFFF' if cell.row==3 else '172B42'); cell.alignment=Alignment(horizontal='center',vertical='center',wrap_text=True)
    if cell.row==3: cell.fill=PatternFill('solid',fgColor='234F79')
    elif cell.row>3:
     cell.fill=PatternFill('solid',fgColor='EAF1F8' if cell.row%2==0 else 'FFFFFF'); cell.border=Border(bottom=Side(style='thin',color='D5DFE9'))
    color=t.get('activity_colors',{}).get(f'{cell.row}:{cell.column}','')
    if re.fullmatch(r'#[0-9a-fA-F]{6}',color): cell.fill=PatternFill('solid',fgColor=color[1:])
   s.row_dimensions[row[0].row].height=30 if row[0].row>3 else 24
  for k in range(1,n+1): s.column_dimensions[get_column_letter(k)].width=18 if k>3 else 14
  if t['headers'][:3]==['Thứ','Buổi','Tiết']:matrix_borders(s,4,3)
  s.freeze_panes='B4'; s.print_title_rows='1:3'; s.sheet_properties.pageSetUpPr.fitToPage=True; s.page_setup.orientation='landscape'; s.page_setup.paperSize=s.PAPERSIZE_A4; s.page_setup.fitToWidth=1; s.page_setup.fitToHeight=0
 if not w.worksheets: w.create_sheet('Không có dữ liệu')
 if data['warnings']:
  s=w.create_sheet('Cảnh báo'); s.append(['Cảnh báo trước khi xuất']);
  for x in data['warnings']: s.append([x])
  s.column_dimensions['A'].width=100
 out=io.BytesIO(); w.save(out); out.seek(0); return out

def install(m):
 @m.app.get('/api/output/{pid}/{rid}')
 def output(pid:int,rid:str,view:str='classes',entity:int=0,group:int=0,session:str='all',activity:str='all',title:str='',effective:str='',layout:str='matrix',download:bool=False):
  if view not in ('classes','teachers') or session not in ('all','Sáng','Chiều') or layout not in ('matrix','individual','vnedu'): raise HTTPException(422,'Bộ lọc không hợp lệ')
  if layout=='vnedu' and view!='classes': raise HTTPException(422,'Chọn xuất theo lớp')
  with m.db() as c: data=build(c,pid,rid,view,entity,group,session,activity,title,effective,layout)
  if download: return StreamingResponse(workbook(data),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename=TKB_'+str(pid)+'.xlsx'})
  return data
