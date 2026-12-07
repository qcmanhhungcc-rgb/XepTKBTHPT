from pathlib import Path
import sqlite3, io, re, os
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from database import transaction
from migrations import check_version

DB=Path(os.environ.get('TKB_DB_PATH', str(Path(__file__).parent/'data'/'edu.sqlite3'))).expanduser().resolve()
if os.environ.get('TKB_DB_PATH') and not DB.is_file():
 raise RuntimeError('Không tìm thấy CSDL đã cấu hình: '+str(DB))
# field: (Vietnamese label, type, required, reference table)
def f(label, kind='text', required=True, ref=None, options=None): return dict(label=label,type=kind,required=required,ref=ref,options=options)
LEVELS=['THCS','THPT']
ACTIVITIES=['Chính khóa','Dạy học buổi 2','Học ôn','Phụ đạo','Bồi dưỡng HSG','Chuyên đề','Khác']
SCHEMA={
'schools':('Thông tin trường',{'code':f('Mã trường'),'name':f('Tên trường'),'level':f('Cấp học','text',False,options=LEVELS),'authority':f('Cơ quan chủ quản',required=False),'address':f('Địa chỉ',required=False)}),
'years':('Năm học',{'code':f('Mã năm học'),'name':f('Năm học'),'school_id':f('Trường','ref',True,'schools')}),
 'terms':('Học kỳ',{'code':f('Mã học kỳ'),'name':f('Tên học kỳ'),'year_id':f('Năm học','ref',True,'years')}),
 'slots':('Khung thời gian',{'code':f('Mã vị trí'),'name':f('Tên vị trí'),'term_id':f('Học kỳ','ref',True,'terms'),'day':f('Thứ (2–8)','number'),'session':f('Buổi'),'period':f('Tiết','number'),'activity':f('Loại hình dạy học','text',False,options=ACTIVITIES+['Linh hoạt','Không sử dụng'])}),
 'projects':('Phương án TKB',{'code':f('Mã phương án'),'name':f('Tên phương án'),'term_id':f('Học kỳ','ref',True,'terms'),'effective':f('Ngày áp dụng','date',False)}),
 'departments':('Tổ chuyên môn',{'code':f('Mã tổ'),'name':f('Tên tổ')}),
 'subjects':('Môn học',{'code':f('Mã môn'),'name':f('Tên môn'),'short_name':f('Viết tắt',required=False),'vnedu':f('Tên vnEdu',required=False),'color':f('Màu sắc','color',False)}),
 'teachers':('Giáo viên',{'code':f('Mã GV'),'name':f('Họ tên'),'short_name':f('Tên gọi ngắn',required=False),'department_id':f('Tổ chuyên môn','ref',False,'departments'),'subject_id':f('Môn chính','ref',False,'subjects'),'position':f('Chức vụ',required=False)}),
 'classes':('Lớp học',{'code':f('Mã lớp'),'name':f('Tên lớp'),'grade':f('Khối','number'),'level':f('Cấp học','text',False,options=LEVELS),'size':f('Sĩ số','number'),'teacher_id':f('GVCN','ref',False,'teachers'),'session':f('Buổi học')}),
 'rooms':('Phòng học',{'code':f('Mã phòng'),'name':f('Tên phòng'),'kind':f('Loại phòng'),'capacity':f('Sức chứa','number'),'location':f('Địa điểm',required=False)})}
SCHEMA.update({
 'plans':('Kế hoạch giảng dạy',{'code':f('Mã kế hoạch'),'name':f('Tên kế hoạch'),'term_id':f('Học kỳ','ref',True,'terms'),'class_id':f('Lớp','ref',True,'classes'),'subject_id':f('Môn','ref',True,'subjects'),'activity':f('Loại hình',options=ACTIVITIES),'periods':f('Số tiết/tuần','number'),'session':f('Buổi',options=['Sáng','Chiều','Cả hai'])}),
 'assignments':('Phân công giảng dạy',{'code':f('Mã phân công'),'name':f('Tên phân công'),'plan_id':f('Kế hoạch','ref',True,'plans'),'teacher_id':f('Giáo viên','ref',True,'teachers'),'periods':f('Số tiết/tuần','number'),'room_id':f('Phòng ưu tiên','ref',False,'rooms')})})
def db():
 DB.parent.mkdir(exist_ok=True)
 return transaction(DB)
SCHEMA.update({
 'combinations':('Tổ hợp môn',{'code':f('Mã tổ hợp'),'name':f('Tên tổ hợp')}),
 'combination_subjects':('Môn trong tổ hợp',{'code':f('Mã dòng'),'name':f('Tên dòng'),'combination_id':f('Tổ hợp','ref',True,'combinations'),'subject_id':f('Môn','ref',True,'subjects')}),
 'class_combinations':('Tổ hợp của lớp',{'code':f('Mã dòng'),'name':f('Tên dòng'),'class_id':f('Lớp','ref',True,'classes'),'combination_id':f('Tổ hợp','ref',True,'combinations')}),
 'groups':('Nhóm ghép lớp',{'code':f('Mã nhóm'),'name':f('Tên nhóm'),'term_id':f('Học kỳ','ref',True,'terms'),'subject_id':f('Môn','ref',True,'subjects')}),
 'group_members':('Lớp trong nhóm ghép',{'code':f('Mã dòng'),'name':f('Tên dòng'),'group_id':f('Nhóm','ref',True,'groups'),'class_id':f('Lớp','ref',True,'classes')})})
import constraints
import sys
constraints.register_schema(sys.modules[__name__])
SCHEMA['operation_modes']=('Chế độ thao tác',{'code':f('Mã chế độ'),'name':f('Tên chế độ'),'symbol':f('Ký hiệu',required=False),'color':f('Màu sắc','color'),'behavior':f('Nghiệp vụ',options=['Tự do','Cấm tiết','Hạn chế tiết','Ưu tiên tiết','Bắt buộc dạy','Cố định','Khóa tiết']),'scope':f('Phạm vi',options=['Tất cả','Lớp học','Giáo viên','Môn học','Phòng học']),'sort_order':f('Thứ tự','number')})
RULE_TABLES=('teacher_rules','class_rules','subject_rules','room_rules')
for table in RULE_TABLES:
 SCHEMA[table][1]['mode_id']=f('Chế độ thao tác','ref',False,'operation_modes')
import activities
activities.register(sys.modules[__name__])
import double_periods
double_periods.register(sys.modules[__name__])
def init():
 import groups953
 with db() as c:
  check_version(c)
  new_activities=not c.execute("SELECT 1 FROM sqlite_master WHERE name='activities'").fetchone()
  new_modes=not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='operation_modes'").fetchone()
  for table,(_,fields) in SCHEMA.items():
   cols=['id INTEGER PRIMARY KEY']
   for k,v in fields.items():
    s=k+(' INTEGER' if v['type'] in ('number','ref') else ' TEXT')
    if v['required']: s+=' NOT NULL'
    if k=='code': s+=' COLLATE NOCASE UNIQUE'
    if v['ref']: s+=f" REFERENCES {v['ref']}(id) ON DELETE RESTRICT"
    cols.append(s)
   if table=='plans': cols.append('UNIQUE(term_id,class_id,subject_id,activity,session)')
   if table=='assignments': cols.append('UNIQUE(plan_id,teacher_id)')
   if table in ('combination_subjects','class_combinations','group_members'):
    pair={'combination_subjects':'combination_id,subject_id','class_combinations':'class_id,combination_id','group_members':'group_id,class_id'}[table]; cols.append('UNIQUE('+pair+')')
   if table=='class_activities': cols.append('UNIQUE(project_id,class_id,slot_id)')
   if table=='double_period_rules': cols.append('UNIQUE(project_id,subject_id)')
   if table=='slots': cols.append('UNIQUE(term_id,day,session,period)')
   c.execute(f'CREATE TABLE IF NOT EXISTS {table} ({", ".join(cols)})')
  for table in RULE_TABLES:
   if 'mode_id' not in [r['name'] for r in c.execute(f'PRAGMA table_info({table})')]: c.execute(f'ALTER TABLE {table} ADD COLUMN mode_id INTEGER REFERENCES operation_modes(id) ON DELETE RESTRICT')
  if new_activities:
   c.executemany('INSERT INTO activities(code,name,symbol,color) VALUES(?,?,?,?)',[('LD','Lao động','LĐ','#dcfce7'),('NK','Ngoại khóa','NK','#fed7aa'),('SH','Sinh hoạt tập thể','SHTT','#dbeafe'),('TN','Tình nguyện','TN','#ede9fe'),('HDK','Hoạt động khác','HĐK','#fef3c7')])
  if new_modes:
   for i,(code,name,symbol,color,behavior) in enumerate([('FREE','Tự do','–','#ffffff','Tự do'),('OFF','Nghỉ','N','#fee2e2','Cấm tiết'),('FORBID','Cấm tiết','×','#fca5a5','Cấm tiết'),('AVOID','Hạn chế','!','#fef3c7','Hạn chế tiết'),('PREFER','Ưu tiên','✓','#dcfce7','Ưu tiên tiết'),('FIXED','Cố định','CĐ','#dbeafe','Cố định'),('LOCKED','Khóa tiết','K','#ede9fe','Khóa tiết')]):
    c.execute('INSERT INTO operation_modes(code,name,symbol,color,behavior,scope,sort_order) VALUES(?,?,?,?,?,?,?)',(code,name,symbol,color,behavior,'Tất cả',i))
  c.execute("INSERT OR IGNORE INTO operation_modes(code,name,symbol,color,behavior,scope,sort_order) VALUES('MUST_TEACH','Bắt buộc dạy','BD','#ddd6fe','Bắt buộc dạy','Giáo viên',8)")
  for table,column in [('teachers','short_name'),('schools','level'),('classes','level'),('slots','activity')]:
   if column not in [r['name'] for r in c.execute(f'PRAGMA table_info({table})')]: c.execute(f'ALTER TABLE {table} ADD COLUMN {column} TEXT')
  c.execute("UPDATE classes SET level=CASE WHEN grade BETWEEN 6 AND 9 THEN 'THCS' WHEN grade BETWEEN 10 AND 12 THEN 'THPT' END WHERE level IS NULL")
  groups953.init(c)
init()
app=FastAPI(title='Xếp TKB THPT API',version='1.0.0')

@app.get("/api/offline-identity")
def offline_identity():
 return {"version": app.version, "db": str(DB), "service": os.environ.get("TKB_SERVICE_LABEL", "")}

app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],allow_methods=['*'],allow_headers=['*'])
def fields(t):
 if t not in SCHEMA: raise HTTPException(404,'Danh mục không tồn tại')
 return SCHEMA[t][1]
def clean(t,data):
 out={}
 for k,v in fields(t).items():
  a=data.get(k)
  if isinstance(a,str): a=a.strip()
  if a in ('',None):
   if v['required']: raise HTTPException(422,'Thiếu '+v['label'])
   out[k]=None; continue
  if v['type'] in ('number','ref'):
   try:
    if isinstance(a,bool) or float(a)!=int(float(a)): raise ValueError()
    a=int(float(a))
    if a<0 or (v['type']=='ref' and a==0): raise ValueError()
   except (ValueError,TypeError,OverflowError): raise HTTPException(422,v['label']+' phải là số nguyên hợp lệ')
  else: a=str(a)
  if k=='day' and not 2<=a<=8 or k=='period' and not 1<=a<=20 or k=='grade' and not 6<=a<=12: raise HTTPException(422,v['label']+' ngoài phạm vi')
  if k=='session' and a not in (['Sáng','Chiều'] if t=='slots' else ['Sáng','Chiều','Cả hai']): raise HTTPException(422,'Buổi học không hợp lệ')
  if v['type']=='color' and not re.fullmatch(r'#[0-9a-fA-F]{6}',a): raise HTTPException(422,'Màu không hợp lệ')
  if v['type']=='date':
   from datetime import date
   try: date.fromisoformat(a)
   except ValueError: raise HTTPException(422,'Ngày phải theo YYYY-MM-DD')
  if v.get('options') and a not in v['options']: raise HTTPException(422,v['label']+' không hợp lệ')
  out[k]=a
 if t=='classes':
  level='THCS' if out['grade']<=9 else 'THPT'
  if out['level'] and out['level']!=level: raise HTTPException(422,'Khối không phù hợp cấp học')
  out['level']=level
 if t in ('plans','assignments') and not (0 if t=='plans' else 1)<=out['periods']<=140: raise HTTPException(422,'Số tiết phải từ 1 đến 140')
 if t=='plans' and out['activity'] in ('Học ôn','Dạy học buổi 2') and out['session']!='Chiều': raise HTTPException(422,'Học ôn và buổi 2 phải chọn chiều')
 return out
def validate(c,t,d,id=None):
 constraints.validate(c,t,d,id)
 double_periods.validate(c,t,d,id)
 activities.validate(c,t,d,id)
 if t in RULE_TABLES and d.get('mode_id'):
  mode=c.execute('SELECT * FROM operation_modes WHERE id=?',(d['mode_id'],)).fetchone()
  scope=dict(zip(RULE_TABLES,['Giáo viên','Lớp học','Môn học','Phòng học']))[t]
  if not mode or mode['behavior']!=d['kind'] or mode['scope'] not in ('Tất cả',scope): raise HTTPException(422,'Chế độ không phù hợp ràng buộc')
 if t=='operation_modes' and id:
  old=c.execute('SELECT * FROM operation_modes WHERE id=?',(id,)).fetchone()
  if old and (old['behavior']!=d['behavior'] or old['scope']!=d['scope']) and any(c.execute(f'SELECT 1 FROM {table} WHERE mode_id=?',(id,)).fetchone() for table in RULE_TABLES): raise HTTPException(409,'Chế độ đang sử dụng; không thể đổi nghiệp vụ hoặc phạm vi')
 if t=='class_combinations':
  row=c.execute('SELECT grade FROM classes WHERE id=?',(d['class_id'],)).fetchone()
  if not row or row[0]<10: raise HTTPException(422,'Tổ hợp chỉ áp dụng THPT')
 if t=='assignments':
  plan=c.execute('SELECT periods FROM plans WHERE id=?',(d['plan_id'],)).fetchone()
  if not plan: raise HTTPException(422,'Kế hoạch không tồn tại')
  total=c.execute('SELECT COALESCE(SUM(periods),0) FROM assignments WHERE plan_id=? AND id!=?',(d['plan_id'],id or -1)).fetchone()[0]
  old=c.execute('SELECT plan_id,periods FROM assignments WHERE id=?',(id,)).fetchone() if id else None
  # Assignment links may exist independently of current plan volume.
 if t=='plans':
  row=c.execute('SELECT schools.level FROM terms JOIN years ON years.id=terms.year_id JOIN schools ON schools.id=years.school_id WHERE terms.id=?',(d['term_id'],)).fetchone()
  cls=c.execute('SELECT level,session FROM classes WHERE id=?',(d['class_id'],)).fetchone()
  if not row or not cls: raise HTTPException(422,'Học kỳ hoặc lớp không tồn tại')
  if row[0] and row[0]!=cls[0]: raise HTTPException(422,'Lớp không phù hợp cấp học của trường')
  if cls[1]!='Cả hai' and d['session']!=cls[1]: raise HTTPException(422,'Buổi không phù hợp lớp')
  if cls[0]=='THPT' and d['activity']=='Dạy học buổi 2': raise HTTPException(422,'THPT sử dụng loại hình học ôn')

def insert(c,t,d):
 validate(c,t,d)
 return c.execute(f'INSERT INTO {t} ({",".join(d)}) VALUES ({",".join("?" for _ in d)})',list(d.values())).lastrowid
def integrity(e): return HTTPException(409,'Trùng mã, trùng vị trí hoặc dữ liệu đang được liên kết.')
@app.get('/api/schema')
def schema(): return {k:dict(title=v[0],fields=v[1]) for k,v in SCHEMA.items()}
@app.post('/api/generate-slots')
def generate_slots(data:dict):
 from pydantic import BaseModel, Field, ValidationError
 class Config(BaseModel):
  term_id:int=Field(gt=0)
  days:list[int]
  morning:int=Field(ge=0,le=20)
  afternoon:int=Field(ge=0,le=20)
 try: cfg=Config(**data)
 except ValidationError: raise HTTPException(422,'Cấu hình không hợp lệ')
 if not cfg.days or len(set(cfg.days))!=len(cfg.days) or any(d not in range(2,9) for d in cfg.days) or not cfg.morning+cfg.afternoon: raise HTTPException(422,'Kiểm tra ngày và số tiết')
 with db() as c:
  school=c.execute('SELECT schools.level FROM terms JOIN years ON years.id=terms.year_id JOIN schools ON schools.id=years.school_id WHERE terms.id=?',(cfg.term_id,)).fetchone()
  if not school or school['level'] not in LEVELS: raise HTTPException(422,'Chọn học kỳ và khai báo cấp học của trường trước')
  n=0
  for day in cfg.days:
   for session,count,short in [('Sáng',cfg.morning,'S'),('Chiều',cfg.afternoon,'C')]:
    for period in range(1,count+1):
     if c.execute('SELECT 1 FROM slots WHERE term_id=? AND day=? AND session=? AND period=?',(cfg.term_id,day,session,period)).fetchone(): continue
     activity='Chính khóa' if session=='Sáng' else ('Dạy học buổi 2' if school['level']=='THCS' else 'Học ôn')
     insert(c,'slots',dict(code=f'HK{cfg.term_id}-T{day}-{short}{period}',name=f'{"Chủ nhật" if day==8 else "Thứ "+str(day)} {session} tiết {period}',term_id=cfg.term_id,day=day,session=session,period=period,activity=activity)); n+=1
 return {'count':n}
@app.get('/api/workload')
def workload(term_id:int):
 with db() as c:
  plans=[dict(r) for r in c.execute("SELECT p.*, COALESCE(SUM(a.periods),0) assigned FROM plans p LEFT JOIN assignments a ON a.plan_id=p.id WHERE p.term_id=? GROUP BY p.id",(term_id,))]
  teachers=[dict(r) for r in c.execute("SELECT t.id,t.name,p.activity,SUM(a.periods) periods FROM assignments a JOIN teachers t ON t.id=a.teacher_id JOIN plans p ON p.id=a.plan_id WHERE p.term_id=? GROUP BY t.id,p.activity",(term_id,))]
 return {'plans':plans,'teachers':teachers}
@app.post('/api/seed-subjects')
def seed_subjects(data:dict):
 level=data.get('level')
 if level not in LEVELS: raise HTTPException(422,'Chọn cấp học')
 common=[('TOAN','Toán'),('VAN','Ngữ văn'),('NN','Ngoại ngữ'),('TIN','Tin học'),('CN','Công nghệ'),('GDTC','Giáo dục thể chất'),('HDTN','Hoạt động trải nghiệm, hướng nghiệp'),('GDDP','Nội dung giáo dục địa phương')]
 extra=[('KHTN','Khoa học tự nhiên'),('LSDL','Lịch sử và Địa lí'),('GDCD','Giáo dục công dân'),('NT','Nghệ thuật')] if level=='THCS' else [('LY','Vật lí'),('HOA','Hóa học'),('SINH','Sinh học'),('SU','Lịch sử'),('DIA','Địa lí'),('GDKTPL','Giáo dục kinh tế và pháp luật'),('QPAN','Giáo dục quốc phòng và an ninh'),('AN','Âm nhạc'),('MT','Mĩ thuật')]
 n=0
 with db() as c:
  for code,name in common+extra:
   if c.execute('SELECT 1 FROM subjects WHERE code=? OR name=?',(code,name)).fetchone(): continue
   insert(c,'subjects',clean('subjects',dict(code=code,name=name)));n+=1
 return {'count':n}
def excel_labels(t):
 fs=fields(t)
 return {k: ('Mã '+v['label'].lower() if v['ref'] else v['label']) for k,v in fs.items()}
def excel_mapping(t,headers,explicit=None):
 fs=fields(t); labels=excel_labels(t)
 norm=lambda x: str(x).strip().casefold()
 lookup={norm(k):k for k in fs}
 lookup.update({norm(v):k for k,v in labels.items()})
 # Mã liên kết được phân biệt với tiêu đề ID kỹ thuật cũ.
 result={}; seen=set()
 for i,h in enumerate(headers):
  if h is None: continue
  n=norm(h)
  if n in seen: raise HTTPException(422,'Tiêu đề cột bị trùng')
  seen.add(n)
  k=lookup.get(n)
  if k: result[k]=(i,fs[k]['ref'] is not None and n!=norm(k))
 if explicit:
  for key,h in explicit.items():
   k=lookup.get(norm(key)); matches=[i for i,x in enumerate(headers) if norm(x)==norm(h)]
   if not k or len(matches)!=1: raise HTTPException(422,'Ánh xạ cột không hợp lệ')
   result[k]=(matches[0],bool(fs[k]['ref']))
 if len({i for i,_ in result.values()})!=len(result): raise HTTPException(422,'Một cột được ánh xạ nhiều lần')
 missing=[labels[k] for k,v in fs.items() if v['required'] and k not in result]
 if missing: raise HTTPException(422,'Thiếu cột: '+', '.join(missing))
 return result
def excel_data(c,t,row,mapping):
 data={}
 for k,(i,by_code) in mapping.items():
  value=row[i] if i<len(row) else None
  if by_code and value not in (None,''):
   ref=fields(t)[k]['ref']; found=c.execute(f'SELECT id FROM {ref} WHERE code=?',(str(value).strip(),)).fetchone()
   if not found: raise HTTPException(422,'Không tìm thấy '+excel_labels(t)[k]+': '+str(value))
   value=found[0]
  if fields(t)[k]['type']=='date' and hasattr(value,'date'): value=value.date().isoformat()
  data[k]=value
 return data
import teacher_limits
teacher_limits.install(sys.modules[__name__])
import class_limits
class_limits.install(sys.modules[__name__])
import subject_limits
subject_limits.install(sys.modules[__name__])
import reserve946
reserve946.install(sys.modules[__name__])
import rule_templates
rule_templates.install(sys.modules[__name__])
import optimization
optimization.install(sys.modules[__name__])

@app.get('/api/{t}/export')
def export(t,template:bool=False):
 from urllib.parse import quote
 from openpyxl.styles import Font, PatternFill, Alignment
 from openpyxl.utils import get_column_letter
 fs=fields(t); labels=excel_labels(t); w=Workbook(); s=w.active; s.title=SCHEMA[t][0][:31]; s.append(list(labels.values()))
 with db() as c:
  refs={k:{r['id']:r['code'] for r in c.execute(f"SELECT id,code FROM {v['ref']}")} for k,v in fs.items() if v['ref']}
  if not template:
   for r in c.execute(f'SELECT * FROM {t} ORDER BY id'):
    s.append([refs[k].get(r[k]) if k in refs else r[k] for k in fs])
    for cell in s[s.max_row]:
     if isinstance(cell.value,str): cell.data_type='s'
 for i,cell in enumerate(s[1],1):
  cell.font=Font(bold=True,color='FFFFFF'); cell.fill=PatternFill('solid',fgColor='245B91'); cell.alignment=Alignment(wrap_text=True)
  s.column_dimensions[get_column_letter(i)].width=min(45,max(18,len(str(cell.value))+5))
 s.freeze_panes='A2'; s.auto_filter.ref=s.dimensions
 guide=w.create_sheet('Hướng dẫn'); guide.append(['Cột dữ liệu','Bắt buộc','Cách nhập'])
 for k,v in fs.items(): guide.append([labels[k],'Có' if v['required'] else 'Không',('Nhập mã trong danh mục '+SCHEMA[v['ref']][0]) if v['ref'] else (' / '.join(v['options']) if v['options'] else {'number':'Số nguyên','date':'YYYY-MM-DD','color':'Mã màu #RRGGBB'}.get(v['type'],'Văn bản'))])
 for col,width in [('A',30),('B',15),('C',70)]: guide.column_dimensions[col].width=width
 guide.append(['Lưu ý','','Nhập thêm mới; mã đã tồn tại sẽ bị từ chối. Không sửa tên cột.'])
 b=io.BytesIO(); w.save(b); b.seek(0)
 filename=('Mẫu - ' if template else '')+SCHEMA[t][0]+'.xlsx'
 return StreamingResponse(b,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':"attachment; filename*=UTF-8''"+quote(filename)})
import sys
from advanced import install
install(sys.modules[__name__])
constraints.install(sys.modules[__name__])
import matrix_rules
matrix_rules.install(sys.modules[__name__])
activities.install(sys.modules[__name__])
import timeframe
timeframe.install(sys.modules[__name__])
import data93
data93.install(sys.modules[__name__])
import backup97
backup97.install(sys.modules[__name__])
import solver60
solver60.install(sys.modules[__name__])
import diagnostics4b
diagnostics4b.install(sys.modules[__name__])
import teaching_import
teaching_import.install(sys.modules[__name__])
import bulk_fixed
bulk_fixed.install(sys.modules[__name__])
@app.post('/api/{t}/import')
async def import_xlsx(t,file:UploadFile=File(...)):
 fs=fields(t); raw=await file.read(5_000_001)
 if len(raw)>5_000_000: raise HTTPException(413,'Tệp quá lớn')
 w=None
 try: w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True); rows=iter(w.active.values); headers=list(next(rows))
 except Exception:
  if w is not None: w.close()
  raise HTTPException(422,'Không đọc được tệp XLSX')
 n=0
 try:
  mapping=excel_mapping(t,headers)
  with db() as c:
   c.execute('BEGIN IMMEDIATE')
   for i,row in enumerate(rows,2):
    if i>10001: raise HTTPException(422,'Tối đa 10000 dòng')
    if not any(v is not None for v in row): continue
    try: insert(c,t,clean(t,excel_data(c,t,row,mapping))); n+=1
    except HTTPException as e: raise HTTPException(e.status_code,f'Dòng {i}: {e.detail}')
    except sqlite3.IntegrityError as e: raise HTTPException(409,f'Dòng {i}: trùng mã hoặc liên kết không hợp lệ')
 finally: w.close()
 return {'count':n}
@app.get('/api/{t}')
def listing(t):
 fields(t)
 with db() as c: return [dict(r) for r in c.execute(f'SELECT * FROM {t} ORDER BY id')]
@app.post('/api/department-members')
def department_members(data:dict):
 department=data.get('department_id'); ids=data.get('teacher_ids',[])
 if not isinstance(department,int) or not isinstance(ids,list) or not ids or any(type(x) is not int for x in ids): raise HTTPException(400,'Chọn tổ và giáo viên hợp lệ')
 ids=list(set(ids))
 action=data.get('action','add')
 if action not in ('add','remove'): raise HTTPException(400,'Thao tác không hợp lệ')
 with db() as c:
  c.execute('BEGIN IMMEDIATE')
  if not c.execute('SELECT id FROM departments WHERE id=?',(department,)).fetchone(): raise HTTPException(404,'Không tìm thấy tổ')
  for tid in ids:
   r=c.execute('SELECT department_id FROM teachers WHERE id=?',(tid,)).fetchone()
   if not r: raise HTTPException(404,'Không tìm thấy giáo viên')
   if action=='remove' and r[0]!=department: raise HTTPException(409,'Giáo viên không còn thuộc tổ này')
   if action=='add' and r[0] not in (None,department) and not data.get('allow_transfer'): raise HTTPException(409,'Có giáo viên thuộc tổ khác')
  c.executemany('UPDATE teachers SET department_id=? WHERE id=?',[(None if action=='remove' else department,tid) for tid in ids])
 return {'count':len(ids)}

@app.post('/api/teacher-codes')
def teacher_codes(data:dict):
 import uuid
 changes=data.get('changes')
 if not isinstance(changes,list) or not changes: raise HTTPException(400,'Chưa chọn mã cần đổi')
 updates={}
 for r in changes:
  if not isinstance(r,dict) or type(r.get('id')) is not int or not isinstance(r.get('code'),str) or not r['code'].strip() or r['id'] in updates: raise HTTPException(400,'Dữ liệu mã không hợp lệ')
  updates[r['id']]=(r.get('old_code'),r['code'].strip())
 with db() as c:
  c.execute('BEGIN IMMEDIATE')
  rows={r['id']:r['code'] for r in c.execute('SELECT id,code FROM teachers')}
  for tid,(old,new) in updates.items():
   if tid not in rows or rows[tid]!=old: raise HTTPException(409,'Dữ liệu đã thay đổi, hãy tải lại danh mục')
  final={**rows,**{tid:new for tid,(old,new) in updates.items()}}
  seen=set()
  for code in final.values():
   key=code.casefold()
   if key in seen: raise HTTPException(409,'Trùng mã giáo viên: '+code)
   seen.add(key)
  for tid in updates: c.execute('UPDATE teachers SET code=? WHERE id=?',('__tmp_'+uuid.uuid4().hex,tid))
  for tid,(old,new) in updates.items(): c.execute('UPDATE teachers SET code=? WHERE id=?',(new,tid))
 return {'count':len(updates)}

@app.post('/api/teacher-subject-import')
async def teacher_subject_import(file:UploadFile=File(...), apply:bool=False):
 import unicodedata
 def norm(v):
  return ' '.join(''.join(x for x in unicodedata.normalize('NFD',str(v or '').casefold().replace('đ','d')) if not unicodedata.combining(x)).split())
 try:
  wb=load_workbook(io.BytesIO(await file.read()),read_only=True,data_only=True)
  rows=list(wb.active.values); wb.close()
 except Exception: raise HTTPException(400,'Không đọc được Excel .xlsx')
 if not rows: raise HTTPException(400,'Excel trống')
 headers=[norm(v) for v in rows[0]]
 def col(names): return next((i for i,h in enumerate(headers) if h in names),None)
 ci=col(('ma gv','ma giao vien','code')); si=col(('mon chinh','ma mon chinh','mon hoc','ma mon hoc','mon','ma mon','subject','subject code','subject_id')); ni=col(('ho ten','ho va ten','ten giao vien'))
 if ci is None or si is None: raise HTTPException(400,'Cần cột Mã GV và Môn chính (hoặc Mã môn chính). Tiêu đề đọc được: '+', '.join(str(v) for v in rows[0] if v is not None))
 errors=[]; changes=[]; seen=set(); skipped=0
 with db() as c:
  if apply: c.execute('BEGIN IMMEDIATE')
  teachers={str(r['code']).strip().casefold():dict(r) for r in c.execute('SELECT id,code,name,subject_id FROM teachers')}
  subjects=[dict(r) for r in c.execute('SELECT id,code,name,short_name FROM subjects')]; names={r['id']:r['name'] for r in subjects}
  for line,row in enumerate(rows[1:],2):
   def val(i): return row[i] if i is not None and i<len(row) else None
   if not any(v is not None and str(v).strip() for v in row): continue
   if not norm(val(si)): skipped+=1; continue
   key=str(val(ci) if val(ci) is not None else '').strip().casefold(); t=teachers.get(key)
   matches=[r for r in subjects if norm(val(si)) in [norm(r[k]) for k in ('code','name','short_name') if r[k]]]
   if not t: errors.append(f'Dòng {line}: không tìm thấy mã GV {key}'); continue
   if t['id'] in seen: errors.append(f'Dòng {line}: trùng giáo viên'); continue
   seen.add(t['id'])
   if norm(val(ni)) and norm(val(ni))!=norm(t['name']): errors.append(f'Dòng {line}: họ tên không khớp mã GV'); continue
   if len(matches)!=1: errors.append(f'Dòng {line}: môn không tồn tại hoặc không duy nhất: {val(si)}'); continue
   m=matches[0]
   if t['subject_id']==m['id']: skipped+=1; continue
   changes.append(dict(id=t['id'],code=t['code'],name=t['name'],old=names.get(t['subject_id'],'Chưa khai báo'),new=m['name'],subject_id=m['id']))
  if apply:
   if errors: raise HTTPException(400,'; '.join(errors))
   c.executemany('UPDATE teachers SET subject_id=? WHERE id=?',[(r['subject_id'],r['id']) for r in changes])
 return dict(changes=changes,errors=errors,skipped=skipped,count=len(changes))

@app.post('/api/{t}',status_code=201)
def create(t,data:dict):
 if t in ('plans','assignments'):
  import uuid
  data=dict(data)
  if not data.get('code'): data['code']= ('PC-' if t=='assignments' else 'KH-')+uuid.uuid4().hex[:12]
  if not data.get('name'): data['name']=data['code']
 d=clean(t,data)
 try:
  with db() as c: return {'id':insert(c,t,d)}
 except sqlite3.IntegrityError as e: raise integrity(e)
@app.put('/api/{t}/{id}')
def update(t,id:int,data:dict):
 d=clean(t,data)
 try:
  with db() as c:
   validate(c,t,d,id)
   if not c.execute(f'UPDATE {t} SET '+','.join(k+'=?' for k in d)+' WHERE id=?',[*d.values(),id]).rowcount: raise HTTPException(404,'Không tìm thấy')
 except sqlite3.IntegrityError as e: raise integrity(e)
 return {'id':id}
def purge_teacher(c,id):
 import json
 if not c.execute('SELECT 1 FROM teachers WHERE id=?',(id,)).fetchone(): raise HTTPException(404,'Không tìm thấy giáo viên')
 ids={str(r[0]) for r in c.execute('SELECT id FROM assignments WHERE teacher_id=?',(id,))}
 counts={}
 if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='solver_runs'").fetchone():
  for rid,raw in c.execute('SELECT id,result FROM solver_runs').fetchall():
   try:
    result=json.loads(raw)
    rows=result['rows']
    if not isinstance(rows,list): raise ValueError()
    removed=[r for r in rows if str(r.get('teacher_id'))==str(id) or str(r.get('assignment_id')) in ids]
    keys={(str(r['assignment_id']),str(r['slot_id'])) for r in removed}
    locks=result.get('manual_locks',[])
    newlocks=[x for x in locks if str(x[0]) not in ids and (str(x[0]),str(x[1])) not in keys]
    if removed or newlocks!=locks:
     result['rows']=[r for r in rows if r not in removed]
     result['manual_locks']=newlocks
     result['status']='MANUAL'
     result.setdefault('warnings',[]).append('Đã bỏ tiết do xóa giáo viên; cần phân công lại và kiểm tra TKB.')
     c.execute('UPDATE solver_runs SET result=? WHERE id=?',(json.dumps(result,ensure_ascii=False),rid))
     counts['versions']=counts.get('versions',0)+1
     counts['lessons']=counts.get('lessons',0)+len(removed)
   except (ValueError,TypeError,KeyError,AttributeError,IndexError): raise HTTPException(409,'Lịch sử TKB không đọc được; đã hủy thao tác xóa.')
 counts['fixed']=c.execute('DELETE FROM fixed_lessons WHERE assignment_id IN (SELECT id FROM assignments WHERE teacher_id=?)',(id,)).rowcount
 counts['rules']=c.execute('DELETE FROM teacher_rules WHERE target_id=?',(id,)).rowcount
 counts['assignments']=c.execute('DELETE FROM assignments WHERE teacher_id=?',(id,)).rowcount
 counts['homerooms']=c.execute('UPDATE classes SET teacher_id=NULL WHERE teacher_id=?',(id,)).rowcount
 c.execute('DELETE FROM teachers WHERE id=?',(id,))
 return counts

@app.delete('/api/{t}/{id}')
def delete(t,id:int, cascade:bool=False):
 fields(t)
 try:
  with db() as c:
   c.execute('BEGIN IMMEDIATE')
   if t=='projects' and c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='solver_runs'").fetchone() and c.execute('SELECT 1 FROM solver_runs WHERE project_id=?',(id,)).fetchone(): raise HTTPException(409,'Phương án còn lịch sử TKB; cần xử lý lịch sử trước khi xóa.')
   if t=='teachers':
    if not cascade: raise HTTPException(422,'Cần xác nhận xóa giáo viên và dữ liệu liên quan')
    return {'ok':True,'removed':purge_teacher(c,id)}
   if not c.execute(f'DELETE FROM {t} WHERE id=?',(id,)).rowcount: raise HTTPException(404,'Không tìm thấy')
 except sqlite3.IntegrityError as e: raise HTTPException(409,'Còn liên kết chưa được hỗ trợ; đã hoàn tác toàn bộ thao tác xóa.') from e
 return {'ok':True}

@app.delete('/api/{t}')
def delete_all(t, confirm:bool=False):
 fields(t)
 if not confirm: raise HTTPException(422,'Cần xác nhận xóa tất cả')
 try:
  with db() as c:
   c.execute('BEGIN IMMEDIATE')
   if t=='projects' and c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='solver_runs'").fetchone() and c.execute('SELECT 1 FROM solver_runs LIMIT 1').fetchone(): raise HTTPException(409,'Còn lịch sử TKB; cần xử lý lịch sử trước khi xóa phương án.')
   if t=='assignments':
    c.execute('DELETE FROM fixed_lessons WHERE assignment_id IN (SELECT id FROM assignments)')
   n=c.execute(f'DELETE FROM {t}').rowcount
 except sqlite3.IntegrityError as e: raise integrity(e)
 return {'count':n}

import quality67
quality67.install(sys.modules[__name__])

import manual70
manual70.install(sys.modules[__name__])

import export80
export80.install(sys.modules[__name__])

import export81
export81.install(sys.modules[__name__])

import report83
report83.install(sys.modules[__name__])

from plan_excel944 import install as install_plan_excel944
install_plan_excel944(__import__(__name__))

import merge952
merge952.install(sys.modules[__name__])

import groups953
groups953.install(sys.modules[__name__])

import diagnostics409
diagnostics409.install(sys.modules[__name__])

import beta2_api
beta2_api.install(sys.modules[__name__])
