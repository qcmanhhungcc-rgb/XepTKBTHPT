import io,json
from collections import Counter
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

KEYS=['name','department','position','regular','review','other','assigned','scheduled','morning','afternoon','actual','group_blocks','remaining','extra']
HEADERS=['Giáo viên','Tổ','Chức vụ','Chính khóa KH','Học ôn KH','Khác KH','Tiết KH theo lớp','Đã xếp theo lớp','Thực dạy sáng','Thực dạy chiều','Tổng thực dạy','Buổi ghép','Thiếu tiết KH','Vượt tiết KH']

def build(c,pid,rid=''):
 from afternoon955 import effective_rows,expanded
 from group_report956 import valid_groups,resource_key
 p=c.execute('SELECT term_id FROM projects WHERE id=?',(pid,)).fetchone()
 if not p: raise HTTPException(404,'Không tìm thấy phương án')
 term=p[0]; result={}; warnings=[]
 if rid:
  run=c.execute('SELECT result FROM solver_runs WHERE id=? AND project_id=?',(rid,pid)).fetchone()
  if not run: raise HTTPException(404,'Không tìm thấy phiên bản TKB')
  result=json.loads(run[0])
 session={'morning':'Sáng','afternoon':'Chiều'}.get(result.get('session_scope')); selected=result.get('class_ids')
 raw=[dict(r) for r in c.execute('SELECT a.*,p.activity,p.session,p.class_id,p.subject_id FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE p.term_id=?',(term,)) if (not session or r['session']==session) and (selected is None or r['class_id'] in selected)]
 aa={a['id']:expanded(a) if not rid or result.get('afternoon_unit')=='block3' else a for a in effective_rows(c,term,raw)}
 raw={a['id']:a for a in raw}; planned=Counter(); by=Counter(); counts=Counter(); scheduled=Counter(); actual=Counter(); blocks=set(); seen=set(); events=set(); valid=valid_groups(c,term,result) if rid else {}
 slots={r['id']:dict(r) for r in c.execute('SELECT * FROM slots WHERE term_id=?',(term,))}
 for a in aa.values():
  planned[a['teacher_id']]+=a['periods'];by[a['teacher_id'],a['activity']]+=a['periods']
 for r in result.get('rows',[]):
  i=r['assignment_id']; sid=r['slot_id']; a=raw.get(i); s=slots.get(sid)
  if not a or not s or any(a[k]!=r.get(k) for k in ('class_id','teacher_id','subject_id','room_id')) or a['session']!=s['session'] or s['activity']=='Không sử dụng':
   warnings.append('Tiết không khớp phân công/vị trí hiện tại');continue
  if (i,sid) in seen: warnings.append('Trùng bản ghi tiết');continue
  seen.add((i,sid));t=a['teacher_id'];counts[i]+=1;scheduled[t]+=1
  key=(t,sid,resource_key(r,valid))
  if key not in events: events.add(key);actual[t,s['session']]+=1
  if (i,sid) in valid: blocks.add((t,s['day'],valid[i,sid]))
 if len({(t,s) for t,s,u in events})!=len(events): warnings.append('Có trùng giáo viên không thuộc nhóm ghép hợp lệ; kiểm tra chất lượng trước khi sử dụng thống kê.')
 missing=Counter(); extra=Counter()
 for i in set(aa)|set(counts):
  t=raw[i]['teacher_id']; n=aa.get(i,{}).get('periods',0);missing[t]+=max(0,n-counts[i]);extra[t]+=max(0,counts[i]-n)
 rows=[]
 for t in c.execute('SELECT t.*,d.name department FROM teachers t LEFT JOIN departments d ON d.id=t.department_id ORDER BY t.id'):
  i=t['id'];total=planned[i];ck=by[i,'Chính khóa'];on=by[i,'Học ôn'];m=actual[i,'Sáng'];a=actual[i,'Chiều']
  rows.append(dict(id=i,name=t['name'],department=t['department'] or '',position=t['position'] or '',regular=ck,review=on,other=total-ck-on,assigned=total,scheduled=scheduled[i] if rid else None,morning=m if rid else None,afternoon=a if rid else None,actual=m+a if rid else None,group_blocks=sum(x[0]==i for x in blocks) if rid else None,remaining=missing[i] if rid else None,extra=extra[i] if rid else None))
 return dict(rows=rows,warnings=list(dict.fromkeys(warnings)),has_run=bool(rid),scope_label={'morning':'Sáng','afternoon':'Chiều','both':'Cả hai'}.get(result.get('session_scope'),'Phiên bản cũ / chưa xác định'),morning_rows=sum(1 for r in result.get('rows',[]) if slots.get(r['slot_id'],{}).get('session')=='Sáng'),afternoon_rows=sum(1 for r in result.get('rows',[]) if slots.get(r['slot_id'],{}).get('session')=='Chiều'))

def install(m):
 @m.app.get('/api/teaching-report/{pid}')
 def report(pid:int,rid:str='',download:bool=False):
  with m.db() as c:data=build(c,pid,rid)
  if not download:return data
  w=Workbook();s=w.active;s.title='Thong ke tiet day';keys=KEYS;s.append(HEADERS)
  for r in data['rows']:s.append([r[k] for k in keys])
  for row in s:
   for cell in row:
    if cell.data_type=='f':cell.data_type='s'
    cell.font=Font(name='Times New Roman',size=11,bold=cell.row==1,color='FFFFFF' if cell.row==1 else '000000');cell.alignment=Alignment(wrap_text=True,vertical='center')
    if cell.row==1:cell.fill=PatternFill('solid',fgColor='234F79')
  for i in range(1,len(KEYS)+1):s.column_dimensions[get_column_letter(i)].width=28 if i<=3 else 19
  s.freeze_panes='D2';s.auto_filter.ref=s.dimensions
  if data['warnings']:
   a=w.create_sheet('Canh bao');a.append(['Cảnh báo']);[a.append([v]) for v in data['warnings']]
  out=io.BytesIO();w.save(out);out.seek(0);return StreamingResponse(out,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename=Thong_ke_tiet_day.xlsx'})
