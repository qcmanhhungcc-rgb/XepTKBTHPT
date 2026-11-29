from fastapi import HTTPException
from uuid import uuid4
from double_periods import eligible

def install(m):
 @m.app.post('/api/bulk-fixed')
 def bulk(data:dict):
  try:
   pid,sid,sub=(int(data[k]) for k in ('project_id','slot_id','subject_id'))
   ids=sorted(set(int(i) for i in data['class_ids']))
  except (KeyError,ValueError,TypeError): raise HTTPException(422,'Thiếu thông tin thiết lập')
  if not ids: raise HTTPException(422,'Chọn ít nhất một lớp')
  apply=data.get('apply') is True
  with m.db() as c:
   c.execute('BEGIN IMMEDIATE')
   slot=c.execute('SELECT s.* FROM slots s JOIN projects p ON p.term_id=s.term_id WHERE p.id=? AND s.id=?',(pid,sid)).fetchone()
   if not slot or slot['activity']=='Không sử dụng': raise HTTPException(422,'Vị trí không khả dụng')
   rules={t:list(c.execute('SELECT * FROM '+t+' WHERE project_id=?',(pid,))) for t in m.RULE_TABLES}
   occupied={(r['class_id'],r['slot_id']) for r in c.execute('SELECT * FROM class_activities WHERE project_id=?',(pid,))}
   rows=[]; batch='BF-'+uuid4().hex; c.execute('SAVEPOINT preview')
   for cl in ids:
    cls=c.execute('SELECT name FROM classes WHERE id=?',(cl,)).fetchone(); name=cls[0] if cls else str(cl)
    aa=list(c.execute('SELECT a.*,p.class_id,p.subject_id,p.session,p.activity FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE p.term_id=? AND p.class_id=? AND p.subject_id=? AND p.session IN (?,\'Cả hai\') AND (? IS NULL OR ?=\'\' OR p.activity=?)',(slot['term_id'],cl,sub,slot['session'],None if slot['activity']=='Linh hoạt' else slot['activity'],slot['activity'],slot['activity'])))
    existing=[a for a in aa if c.execute('SELECT 1 FROM fixed_lessons WHERE project_id=? AND slot_id=? AND assignment_id=?',(pid,sid,a['id'])).fetchone()]
    if existing: rows.append(dict(cls=name,status='existing',message='Đã khóa')); continue
    if len(aa)!=1: rows.append(dict(cls=name,status='error',message='Chưa có phân công phù hợp hoặc có nhiều giáo viên; cần chọn riêng')); continue
    a=aa[0]
    try:
     if not eligible(a,slot,rules,occupied): raise HTTPException(422,'Trùng hoạt động hoặc tiết cấm')
     m.insert(c,'fixed_lessons',dict(code=batch+'-'+str(cl),name='Khóa chung – '+name,project_id=pid,assignment_id=a['id'],slot_id=sid))
     rows.append(dict(cls=name,status='new',message='Có thể khóa'))
    except HTTPException as e: rows.append(dict(cls=name,status='error',message=str(e.detail)))
   ok=not any(r['status']=='error' for r in rows)
   if not apply or not ok: c.execute('ROLLBACK TO preview')
   c.execute('RELEASE preview')
   return dict(rows=rows,applied=apply and ok,ready=ok,batch=batch if apply and ok else None)
 @m.app.delete('/api/bulk-fixed/{pid}/{batch}')
 def remove(pid:int,batch:str):
  import re
  if not re.fullmatch(r'BF-[0-9a-f]{32}',batch): raise HTTPException(422,'Mã nhóm không hợp lệ')
  with m.db() as c:
   return {'count':c.execute('DELETE FROM fixed_lessons WHERE project_id=? AND code LIKE ?',(pid,batch+'-%')).rowcount}
