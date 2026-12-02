from fastapi import HTTPException

def register(m):
 f=m.f
 m.SCHEMA['activities']=('Hoạt động ngoài giảng dạy',{'code':f('Mã hoạt động'),'name':f('Tên hoạt động'),'symbol':f('Ký hiệu',required=False),'color':f('Màu sắc','color')})
 m.SCHEMA['class_activities']=('Lịch hoạt động của lớp',{'code':f('Mã lịch'),'name':f('Tên lịch'),'project_id':f('Phương án','ref',True,'projects'),'class_id':f('Lớp','ref',True,'classes'),'activity_id':f('Hoạt động','ref',True,'activities'),'slot_id':f('Vị trí','ref',True,'slots'),'note':f('Ghi chú',required=False)})

def validate(c,t,d,id=None):
 if t=='class_activities':
  if not c.execute('SELECT 1 FROM projects p JOIN slots s ON s.term_id=p.term_id WHERE p.id=? AND s.id=?',(d['project_id'],d['slot_id'])).fetchone(): raise HTTPException(422,'Vị trí không thuộc học kỳ của phương án')
  if c.execute('SELECT 1 FROM fixed_lessons f JOIN assignments a ON a.id=f.assignment_id JOIN plans p ON p.id=a.plan_id WHERE f.project_id=? AND f.slot_id=? AND p.class_id=?',(d['project_id'],d['slot_id'],d['class_id'])).fetchone(): raise HTTPException(422,'Trùng tiết giảng dạy cố định')
 if t=='fixed_lessons':
  if c.execute('SELECT 1 FROM class_activities x JOIN assignments a ON a.id=? JOIN plans p ON p.id=a.plan_id WHERE x.class_id=p.class_id AND x.project_id=? AND x.slot_id=?',(d['assignment_id'],d['project_id'],d['slot_id'])).fetchone(): raise HTTPException(422,'Lớp đã có hoạt động tại vị trí này')

def scheduled(c,pid,result):
 """Current class activities within the saved timetable scope."""
 scope=result.get('class_ids'); session=result.get('session_scope')
 for r in c.execute('SELECT x.*,a.name AS activity_name,a.color,s.day,s.session,s.period FROM class_activities x JOIN activities a ON a.id=x.activity_id JOIN slots s ON s.id=x.slot_id JOIN projects p ON p.id=x.project_id AND p.term_id=s.term_id WHERE x.project_id=?',(pid,)):
  if scope is not None and r['class_id'] not in scope: continue
  if session in ('morning','afternoon') and r['session']!= {'morning':'Sáng','afternoon':'Chiều'}[session]: continue
  if r['session']=='Chiều' and result.get('afternoon_unit')=='block3' and r['period']>3: continue
  yield dict(r)

def install(m):
 import uuid
 @m.app.post('/api/activity-bulk/{pid}')
 def bulk(pid:int,data:dict):
  ids=data.get('ids'); action=data.get('action'); policy=data.get('policy','skip')
  if not isinstance(ids,list) or not ids or any(type(i) is not int for i in ids) or action not in ('delete','copy') or policy not in ('skip','overwrite') or data.get('confirm') is not True: raise HTTPException(422,'Phạm vi hoặc xác nhận không hợp lệ')
  ids=list(dict.fromkeys(ids)); source=data.get('source')
  with m.db() as c:
   c.execute('BEGIN IMMEDIATE')
   if not c.execute('SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone(): raise HTTPException(404,'Không tìm thấy phương án')
   for i in ids+([source] if action=='copy' else []):
    if type(i) is not int or not c.execute('SELECT 1 FROM classes WHERE id=?',(i,)).fetchone(): raise HTTPException(422,'Lớp không hợp lệ')
   count=skipped=0
   if action=='delete':
    for i in ids: count+=c.execute('DELETE FROM class_activities WHERE project_id=? AND class_id=?',(pid,i)).rowcount
   else:
    rows=list(c.execute('SELECT * FROM class_activities WHERE project_id=? AND class_id=?',(pid,source)))
    selected=data.get('activity_ids')
    if 'activity_ids' in data:
     if not isinstance(selected,list) or not selected or any(type(i) is not int for i in selected) or not set(selected)<= {r['id'] for r in rows}: raise HTTPException(422,'Danh sách lịch hoạt động nguồn không hợp lệ')
     rows=[r for r in rows if r['id'] in selected]
    for i in ids:
     if i==source: continue
     for r in rows:
      d={k:r[k] for k in ('name','project_id','activity_id','slot_id','note')}; d.update(class_id=i,code='HD-'+uuid.uuid4().hex)
      old=c.execute('SELECT id FROM class_activities WHERE project_id=? AND class_id=? AND slot_id=?',(pid,i,r['slot_id'])).fetchone()
      if old and policy=='skip': skipped+=1; continue
      validate(c,'class_activities',d)
      if old: c.execute('DELETE FROM class_activities WHERE id=?',(old['id'],))
      m.insert(c,'class_activities',d); count+=1
   return dict(count=count,skipped=skipped)
