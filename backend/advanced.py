import io, uuid, sqlite3
from fastapi import HTTPException, UploadFile, File, Form
from openpyxl import load_workbook
import json

def install(m):
 app=m.app
 def fail(s): raise HTTPException(422,s)
 def uid(): return uuid.uuid4().hex[:16]
 def save(c,t,d): return m.insert(c,t,m.clean(t,d))
 def transaction(fn):
  try:
   with m.db() as c:
    c.execute('BEGIN IMMEDIATE'); return fn(c)
  except sqlite3.IntegrityError as e: raise m.integrity(e)
 @app.get('/api/version')
 def version(): return {'version':app.version}
 @app.post('/api/advanced/classes')
 def classes(d:dict):
  def work(c):
   grade=int(d['grade']); names=[x.strip() for x in d['names'].split(',') if x.strip()]
   if not names or len(names)>100: fail('Nhập 1–100 tên lớp')
   for name in names: save(c,'classes',dict(code=name,name=name,grade=grade,size=d['size'],session=d['session']))
   return {'count':len(names)}
  return transaction(work)
 @app.post('/api/advanced/matrix')
 def matrix(d:dict):
  def work(c):
   mode=d.get('mode'); cells=d.get('cells',[])
   if mode not in ('plans','assignments') or not isinstance(cells,list) or len(cells)>10000: fail('Ma trận không hợp lệ')
   # Only changed cells are sent. Apply decreases first to allow teacher redistribution.
   pending=[]
   seen=set()
   for x in cells:
    if not isinstance(x,dict): fail('Ô ma trận không hợp lệ')
    n=x.get('periods')
    if type(n)!=int or not 0<=n<=140: fail('Số tiết phải là số nguyên 0–140')
    required=('class_id','subject_id') if mode=='plans' or x.get('plan_id') is None else ('plan_id',)
    if mode=='assignments': required+=('teacher_id',)
    if any(type(x.get(k)) is not int or x[k]<=0 for k in required): fail('Mã liên kết ô ma trận không hợp lệ')
    if mode=='plans' or x.get('plan_id') is None:
     if any(k not in d for k in ('term_id','activity','session')): fail('Thiếu phạm vi ma trận')
    if mode=='plans':
     keys=dict(term_id=d['term_id'],class_id=x['class_id'],subject_id=x['subject_id'],activity=d['activity'],session=d['session'])
    else:
     if x.get('plan_id') is None:
      pk=dict(term_id=d['term_id'],class_id=x['class_id'],subject_id=x['subject_id'],activity=d['activity'],session=d['session'])
      p=c.execute('SELECT id FROM plans WHERE '+' AND '.join(k+'=?' for k in pk),list(pk.values())).fetchone()
      if not p and not n: continue
      if not p:
       save(c,'plans',dict(pk,code=uid(),name='KH',periods=0))
       p=c.execute('SELECT id FROM plans WHERE '+' AND '.join(k+'=?' for k in pk),list(pk.values())).fetchone()
      x=dict(x,plan_id=p['id'])
     plan=c.execute('SELECT * FROM plans WHERE id=?',(x['plan_id'],)).fetchone()
     if not plan or any(k in d and d[k]!=plan[k] for k in ('term_id','activity','session')): fail('Kế hoạch không thuộc phạm vi ma trận')
     if any(k in x and x[k]!=plan[k] for k in ('class_id','subject_id')): fail('Lớp hoặc môn không khớp kế hoạch')
     if not c.execute('SELECT 1 FROM teachers WHERE id=?',(x['teacher_id'],)).fetchone(): fail('Giáo viên không tồn tại')
     keys=dict(plan_id=x['plan_id'],teacher_id=x['teacher_id'])
    key=tuple(keys.values())
    if key in seen: fail('Ma trận chứa ô trùng lặp; hãy tải lại dữ liệu.')
    seen.add(key)
    old=c.execute('SELECT * FROM '+mode+' WHERE '+' AND '.join(k+'=?' for k in keys),list(keys.values())).fetchone()
    pending.append((n-(old['periods'] if old else 0),n,keys,old))
   for _,n,keys,old in sorted(pending,key=lambda x:x[0]):
    if n==0:
     if old:
      if mode=='plans':
       total=c.execute('SELECT COALESCE(SUM(periods),0) FROM assignments WHERE plan_id=?',(old['id'],)).fetchone()[0]
       if total:
        c.execute('UPDATE plans SET periods=0 WHERE id=?',(old['id'],))
        continue
      c.execute('DELETE FROM '+mode+' WHERE id=?',(old['id'],))
    elif old:
     data=dict(old);data['periods']=n;data=m.clean(mode,data);m.validate(c,mode,data,old['id']);c.execute('UPDATE '+mode+' SET periods=? WHERE id=?',(n,old['id']))
    else: save(c,mode,dict(keys,code=uid(),name='KH' if mode=='plans' else 'PC',periods=n))
   return {'count':len(cells)}
  return transaction(work)
 @app.post('/api/advanced/reset-teaching')
 def reset_teaching(d:dict):
  from timeframe import backup
  term=d.get('term_id');mode=d.get('mode')
  if type(term)!=int or mode not in ('plans','assignments') or d.get('confirm')!='XOA TAT CA':fail('Cần xác nhận xóa toàn bộ học kỳ')
  with m.db() as c:
   if not c.execute('SELECT 1 FROM terms WHERE id=?',(term,)).fetchone():fail('Học kỳ không tồn tại')
  path=backup(m)
  def work(c):
   ids='SELECT a.id FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE p.term_id=?'
   fixed=c.execute('DELETE FROM fixed_lessons WHERE assignment_id IN ('+ids+')',(term,)).rowcount
   groups=c.execute('DELETE FROM afternoon_groups WHERE term_id=?',(term,)).rowcount
   assignments=c.execute('DELETE FROM assignments WHERE plan_id IN (SELECT id FROM plans WHERE term_id=?)',(term,)).rowcount
   plans=c.execute('UPDATE plans SET periods=0 WHERE term_id=? AND periods<>0',(term,)).rowcount if mode=='plans' else 0
   return dict(plans=plans,assignments=assignments,fixed=fixed,groups=groups,backup=path)
  return transaction(work)
 @app.post('/api/advanced/import')
 async def excel(table:str=Form(...),mapping:str=Form(...),sheet:str=Form(''),file:UploadFile=File(...)):
  fs=m.fields(table); raw=await file.read(5000001)
  if len(raw)>5000000: fail('Tệp quá lớn')
  w=None
  try:
   mp=json.loads(mapping); w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True); ws=w[sheet] if sheet else w.active; rows=iter(ws.values); headers=list(next(rows))
   if not isinstance(mp,dict): fail('Ánh xạ không hợp lệ')
   mp=m.excel_mapping(table,headers,mp)
  except HTTPException:
   if w is not None: w.close()
   raise
  except Exception:
   if w is not None: w.close()
   fail('Không đọc được Excel hoặc ánh xạ')
  def work(c):
   count=0
   for i,row in enumerate(rows,2):
    if i>10001: fail('Tối đa 10000 dòng')
    if not any(v is not None for v in row): continue
    try:
     data=m.excel_data(c,table,row,mp)
     save(c,table,data);count+=1
    except (HTTPException,sqlite3.IntegrityError) as e: fail(f'Dòng {i}: '+str(getattr(e,'detail',e)))
   return {'count':count}
  try: return transaction(work)
  finally: w.close()
