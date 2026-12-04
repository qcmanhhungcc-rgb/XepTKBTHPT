"""Round-trip school plan matrix; preview never writes to the database."""
import io
from fastapi import HTTPException, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

def install(m):
 def context(c,term,activity,session):
  if not c.execute('SELECT 1 FROM terms WHERE id=?',(term,)).fetchone(): raise HTTPException(422,'Học kỳ không tồn tại')
  if activity not in ('Chính khóa','Học ôn','Dạy học buổi 2','Phụ đạo','Bồi dưỡng HSG','Chuyên đề','Khác') or session not in ('Sáng','Chiều','Cả hai'): raise HTTPException(422,'Phạm vi không hợp lệ')
  classes=list(c.execute('SELECT id,code,name FROM classes ORDER BY name,id'))
  subjects=list(c.execute('SELECT id,code,name,short_name FROM subjects ORDER BY name,id'))
  plans={(r['class_id'],r['subject_id']):r['periods'] for r in c.execute('SELECT * FROM plans WHERE term_id=? AND activity=? AND session=?',(term,activity,session))}
  return classes,subjects,plans
 @m.app.get('/api/teaching/plan-excel944')
 def export(term_id:int,activity:str,session:str,template:bool=False,class_ids:str="",subject_ids:str=""):
  with m.db() as c: classes,subjects,plans=context(c,term_id,activity,session)
  def ordered(rows,raw):
   if not raw:return rows
   try: ids=[int(x) for x in raw.split(",")]
   except ValueError:raise HTTPException(422,"Thứ tự danh mục không hợp lệ")
   by_id={r["id"]:r for r in rows}
   if len(ids)!=len(by_id) or set(ids)!=set(by_id):raise HTTPException(422,"Danh mục đã thay đổi, hãy tải lại trang")
   return [by_id[i] for i in ids]
  classes=ordered(classes,class_ids);subjects=ordered(subjects,subject_ids)
  w=Workbook(); s=w.active;s.title='Ke hoach';s.append(['Mã lớp','Lớp']+[x['code'] for x in subjects])
  for cl in classes:s.append([cl['code'],cl['name']]+[None if template else plans.get((cl['id'],x['id']),0) for x in subjects])
  for row in s.iter_rows(min_row=1,max_row=1):
   for cell in row:cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='24588A');cell.alignment=Alignment(wrap_text=True)
  s.freeze_panes='C2';s.column_dimensions['A'].width=18;s.column_dimensions['B'].width=18
  for i in range(3,len(subjects)+3):s.column_dimensions[get_column_letter(i)].width=18
  info=w.create_sheet('Pham vi');info.append(['TKB_PLAN_944',term_id,activity,session,'single_header']);info.append(['Đơn vị: '+('buổi (1 = 3 tiết)' if session=='Chiều' else 'tiết')]);info.append(['Ô trống: giữ nguyên; 0: lưu 0 tiết, giữ phân công nếu có; số nguyên 1–140: cập nhật.']);info.append(['Không sửa mã lớp, mã môn hoặc phạm vi. Không nhập công thức.'])
  b=io.BytesIO();w.save(b);b.seek(0);return StreamingResponse(b,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Cache-Control':'no-store','Content-Disposition':'attachment; filename='+('Mau_ke_hoach_trong.xlsx' if template else 'Ke_hoach_toan_truong.xlsx')})
 @m.app.post('/api/teaching/plan-excel944/preview')
 async def preview(term_id:int=Form(...),activity:str=Form(...),session:str=Form(...),file:UploadFile=File(...)):
  raw=await file.read(5000001)
  if len(raw)>5000000:raise HTTPException(422,'Tệp quá lớn')
  try:w=load_workbook(io.BytesIO(raw),read_only=True,data_only=False)
  except Exception:raise HTTPException(422,'Không đọc được tệp .xlsx')
  try:
   with m.db() as c:classes,subjects,plans=context(c,term_id,activity,session)
   if 'Pham vi' not in w or 'Ke hoach' not in w:raise HTTPException(422,'Hãy sử dụng mẫu xuất từ phần mềm')
   if tuple(next(w['Pham vi'].values))[:4]!=('TKB_PLAN_944',term_id,activity,session):raise HTTPException(422,'Tệp không đúng học kỳ, hoạt động hoặc buổi đang chọn')
   s=w['Ke hoach'];cm={x['code']:x for x in classes};sm={x['code']:x for x in subjects};rows=iter(s.values);h=list(next(rows,()));metadata=tuple(next(w['Pham vi'].values));legacy=metadata[4:5]!=('single_header',)
   if legacy:next(rows,None)
   if h[:2]!=['Mã lớp','Lớp'] or len(h)<3 or len(h)>10002 or len(set(h[2:]))!=len(h[2:]) or any(x not in sm for x in h[2:]):raise HTTPException(422,'Mã môn không hợp lệ hoặc trùng')
   changes=[];seen=set()
   for i,row in enumerate(rows,3 if legacy else 2):
    if i>10002:raise HTTPException(422,'Quá nhiều dòng')
    if not any(v is not None for v in row):continue
    code=row[0]
    if code not in cm or code in seen:raise HTTPException(422,f'Dòng {i}: mã lớp sai hoặc trùng')
    seen.add(code);cl=cm[code]
    for j,v in enumerate(row[2:],2):
     if v is None:continue
     if j>=len(h) or type(v) is not int or not 0<=v<=140:raise HTTPException(422,f'Dòng {i}, cột {j+1}: cần số nguyên 0–140')
     sub=sm[h[j]];old=plans.get((cl['id'],sub['id']),0)
     if old!=v:changes.append(dict(class_id=cl['id'],subject_id=sub['id'],periods=v,old=old,class_name=cl['name'],subject_name=sub['name']))
     if len(changes)>10000:raise HTTPException(422,'Tối đa 10000 ô thay đổi')
   return {'changes':changes}
  finally:w.close()
