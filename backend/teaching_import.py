import io, re, unicodedata, sqlite3
from fastapi import UploadFile, File, Form, HTTPException
from openpyxl import load_workbook

def norm(x):
 s=unicodedata.normalize('NFD',str(x or '').casefold()).replace('đ','d')
 return re.sub(r'[^a-z0-9]','', ''.join(c for c in s if not unicodedata.combining(c)))

def read_rows(raw):
 if raw.startswith(b'\xd0\xcf'):
  try: import xlrd
  except ImportError: raise HTTPException(422,'Cần cài xlrd: python -m pip install xlrd')
  try:
   s=xlrd.open_workbook(file_contents=raw).sheet_by_index(0)
   return [s.row_values(i) for i in range(s.nrows)]
  except Exception: raise HTTPException(422,'Không đọc được XLS')
 try:
  w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
  try: return list(w.active.values)
  finally: w.close()
 except Exception: raise HTTPException(422,'Không đọc được Excel')

def parse(rows):
 header=next(((i,[norm(x) for x in r]) for i,r in enumerate(rows[:30]) if 'hotengiaovien' in [norm(x) for x in r] and any(norm(x).startswith('phancong') for x in r)),None)
 if not header: raise HTTPException(422,'Thiếu cột Họ tên giáo viên hoặc Phân công học kỳ')
 i,h=header; cols=[j for j,x in enumerate(h) if x.startswith('phancong')]
 if len(cols)!=1: raise HTTPException(422,'Chỉ hỗ trợ một cột phân công mỗi tệp')
 a,b=h.index('hotengiaovien'),cols[0]; result=[]; errors=[]
 for n,r in enumerate(rows[i+1:],i+2):
  teacher=str(r[a] or '').strip() if len(r)>a else ''; value=str(r[b] or '').strip() if len(r)>b else ''
  if not value: continue
  for part in re.split(r';|\n',value):
   if not part.strip(): continue
   if ':' not in part or not teacher: errors.append(f'Dòng {n}: thiếu giáo viên hoặc dấu hai chấm'); continue
   subject,classes=part.split(':',1)
   for cls in classes.split(','):
    if cls.strip(): result.append((n,teacher,subject.strip(),cls.strip()))
   if not classes.strip(): errors.append(f'Dòng {n}: thiếu lớp')
 return result,errors

def install(m):
 @m.app.post('/api/teaching/import')
 async def import_teaching(file:UploadFile=File(...),term_id:int=Form(...),activity:str=Form('Chính khóa'),session:str=Form('Sáng'),commit:bool=Form(False)):
  raw=await file.read(5000001)
  if len(raw)>5000000: raise HTTPException(413,'Tệp quá lớn')
  items,errors=parse(read_rows(raw)); preview=[]; seen=set()
  with m.db() as c:
   c.execute('BEGIN IMMEDIATE')
   if not c.execute('SELECT 1 FROM terms WHERE id=?',(term_id,)).fetchone(): raise HTTPException(422,'Học kỳ không tồn tại')
   def resolve(table,value):
    key=norm(value); matches=[r for r in c.execute('SELECT * FROM '+table) if key in {norm(r['name']),norm(r['code'])} or (table=='subjects' and key in {norm(r['short_name']),norm(r['vnedu'])})];
    if len(matches)!=1: raise ValueError(f'{value}: không tìm thấy hoặc trùng danh mục {table}')
    return matches[0]
   for n,t,s,cl in items:
    try:
     teacher=resolve('teachers',t); subject=resolve('subjects',s); cls=resolve('classes',cl)
     plans=c.execute('SELECT * FROM plans WHERE term_id=? AND class_id=? AND subject_id=? AND activity=? AND session=?',(term_id,cls['id'],subject['id'],activity,session)).fetchall()
     if len(plans)!=1: raise ValueError('Không có kế hoạch phù hợp học kỳ, loại hình và buổi')
     p=plans[0]; key=(p['id'],teacher['id'])
     if key in seen: raise ValueError('Trùng phân công trong tệp')
     seen.add(key)
     existing=c.execute('SELECT * FROM assignments WHERE plan_id=?',(p['id'],)).fetchall()
     if existing:
      if len(existing)==1 and existing[0]['teacher_id']==teacher['id'] and existing[0]['periods']==p['periods']: status='Đã có'
      else: raise ValueError('Kế hoạch đã có phân công khác hoặc chia tiết; cần xử lý thủ công')
     else:
      d=m.clean('assignments',dict(code=f'PC-{p["id"]}-{teacher["id"]}',name=f'{t} – {s} – {cl}',plan_id=p['id'],teacher_id=teacher['id'],periods=p['periods']))
      m.insert(c,'assignments',d); status='Thêm mới'
     preview.append(dict(row=n,teacher=t,subject=s,cls=cl,periods=p['periods'],status=status))
    except (ValueError,HTTPException,sqlite3.IntegrityError) as e: errors.append(f'Dòng {n} – {t} – {s} – {cl}: {getattr(e,"detail",str(e))}')
   if not items: errors.append('Không có phân công trong tệp')
   if errors or not commit: c.rollback()
  return dict(rows=preview,errors=errors,count=sum(x['status']=='Thêm mới' for x in preview) if commit and not errors else 0)
