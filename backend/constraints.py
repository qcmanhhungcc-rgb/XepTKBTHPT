from fastapi import HTTPException
from constraint_catalog502 import POSITION_MODES, LIMIT_KINDS, SOFT_POSITION, audit_position

def register_schema(m):
 f=m.f
 for table, title, target, label in [('teacher_rules','Ràng buộc giáo viên','teachers','Giáo viên'),('class_rules','Ràng buộc lớp học','classes','Lớp'),('room_rules','Ràng buộc phòng học','rooms','Phòng'),('subject_rules','Ràng buộc môn học','subjects','Môn')]:
  m.SCHEMA[table]=(title,{'code':f('Mã ràng buộc'),'name':f('Tên ràng buộc'),'project_id':f('Phương án','ref',True,'projects'),'target_id':f(label,'ref',True,target),'slot_id':f('Vị trí','ref',False,'slots'),'kind':f('Kiểu ràng buộc',options=[k for k in POSITION_MODES if k!='Bắt buộc dạy']+list(LIMIT_KINDS)),'limit_value':f('Giới hạn số tiết','number',False),'weight':f('Mức ưu tiên','number',False)})
 m.SCHEMA['teacher_rules'][1]['kind']['options'].append('Bắt buộc dạy')
 m.SCHEMA['fixed_lessons']=('Tiết cố định',{'code':f('Mã tiết cố định'),'name':f('Tên tiết cố định'),'project_id':f('Phương án','ref',True,'projects'),'assignment_id':f('Phân công','ref',True,'assignments'),'slot_id':f('Vị trí','ref',True,'slots')})

def validate(c,t,d,id=None):
 if t not in ('teacher_rules','class_rules','room_rules','subject_rules','fixed_lessons'): return
 project=c.execute('SELECT term_id FROM projects WHERE id=?',(d['project_id'],)).fetchone()
 if not project: raise HTTPException(422,'Phương án không tồn tại')
 if d['slot_id']:
  slot=c.execute('SELECT * FROM slots WHERE id=?',(d['slot_id'],)).fetchone()
  if not slot or slot['term_id']!=project[0]: raise HTTPException(422,'Vị trí không thuộc học kỳ của phương án')
 if t=='fixed_lessons':
  a=c.execute('SELECT p.term_id,p.session,p.activity,p.class_id,a.teacher_id,a.room_id,CASE WHEN (SELECT COUNT(*) FROM assignments WHERE plan_id=p.id)=1 THEN p.periods ELSE a.periods END AS periods FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE a.id=?',(d['assignment_id'],)).fetchone()
  if not a or a['term_id']!=project[0]: raise HTTPException(422,'Phân công không thuộc học kỳ của phương án')
  if a['session'] not in ('Cả hai',slot['session']) or slot['activity'] and slot['activity'] not in ('Linh hoạt',a['activity']): raise HTTPException(422,'Tiết cố định không phù hợp buổi hoặc loại hình')
  others=c.execute('SELECT f.assignment_id,p.class_id,a.teacher_id,a.room_id FROM fixed_lessons f JOIN assignments a ON a.id=f.assignment_id JOIN plans p ON p.id=a.plan_id WHERE f.project_id=? AND f.slot_id=? AND f.id!=?',(d['project_id'],d['slot_id'],id or -1)).fetchall()
  if any(r['class_id']==a['class_id'] or r['teacher_id']==a['teacher_id'] or a['room_id'] and r['room_id']==a['room_id'] for r in others): raise HTTPException(422,'Tiết cố định trùng lớp, giáo viên hoặc phòng ưu tiên')
  n=c.execute('SELECT COUNT(*) FROM fixed_lessons WHERE project_id=? AND assignment_id=? AND id!=?',(d['project_id'],d['assignment_id'],id or -1)).fetchone()[0]
  from afternoon955 import actual
  if n>=actual(a): raise HTTPException(422,'Số tiết cố định vượt phân công')
 else:
  if d['kind']=='Bắt buộc dạy' and t!='teacher_rules': raise HTTPException(422,'Chỉ áp dụng giáo viên')
  is_slot=d['kind'] in POSITION_MODES
  if is_slot!=bool(d['slot_id']): raise HTTPException(422,'Chỉ chọn vị trí đối với cấm hoặc hạn chế tiết')
  if not is_slot and (d['limit_value'] is None or not 1<=d['limit_value']<=40): raise HTTPException(422,'Giới hạn phải từ 1 đến 40 tiết')
  if is_slot and d['limit_value'] is not None: raise HTTPException(422,'Không nhập giới hạn cho ràng buộc theo vị trí')
  if d['kind'] in SOFT_POSITION and not 1<=(d['weight'] or 0)<=100: raise HTTPException(422,'Mức ưu tiên phải từ 1 đến 100')
  if d['kind'] not in SOFT_POSITION and d['weight'] is not None: raise HTTPException(422,'Chỉ nhập mức ưu tiên cho hạn chế tiết')

def install(m):
 @m.app.get('/api/readiness/{project_id}')
 def readiness(project_id:int):
  issues=[]
  def issue(level, message): issues.append(dict(level=level,message=message))
  with m.db() as c:
   project=c.execute('SELECT * FROM projects WHERE id=?',(project_id,)).fetchone()
   if not project: raise HTTPException(404,'Không tìm thấy phương án')
   term=project['term_id']; slots=list(c.execute('SELECT * FROM slots WHERE term_id=?',(term,))); plans=list(c.execute('SELECT p.*,cl.name AS class_name,s.name AS subject_name FROM plans p JOIN classes cl ON cl.id=p.class_id JOIN subjects s ON s.id=p.subject_id WHERE p.term_id=?',(term,)))
   if not slots: issue('Lỗi','Chưa có khung thời gian')
   if not any(p['periods']>0 for p in plans): issue('Lỗi','Chưa có kế hoạch giảng dạy')
   rules={t:list(c.execute('SELECT * FROM '+t+' WHERE project_id=?',(project_id,))) for t in ('teacher_rules','class_rules','room_rules','subject_rules')}
   for level,message in audit_position(rules): issue(level,message)
   occupied={(r['class_id'],r['slot_id']) for r in c.execute('SELECT * FROM class_activities WHERE project_id=?',(project_id,))}
   fixed=list(c.execute('SELECT * FROM fixed_lessons WHERE project_id=?',(project_id,)))
   for p in plans:
    from afternoon955 import effective
    assignments=effective(p,c.execute('SELECT * FROM assignments WHERE plan_id=?',(p['id'],)));  total=sum(a['periods'] for a in assignments); label=p['class_name']+' – '+p['subject_name']+' ('+p['activity']+', '+p['session']+')'
    if total!=p['periods']: issue('Lỗi',f'{label}: phân công {total}/{p["periods"]} '+('buổi' if p['session']=='Chiều' else 'tiết'))
    eligible=[s for s in slots if s['activity']!='Không sử dụng' and (p['class_id'],s['id']) not in occupied and p['session'] in ('Cả hai',s['session']) and (not s['activity'] or s['activity']=='Linh hoạt' or s['activity']==p['activity'])]
    from afternoon955 import actual
    if len(eligible)<actual(p): issue('Lỗi',label+': không đủ vị trí phù hợp')
    for a in assignments:
     blocked={r['slot_id'] for t,target in [('teacher_rules',a['teacher_id']),('class_rules',p['class_id']),('subject_rules',p['subject_id']),('room_rules',a['room_id'])] for r in rules[t] if r['target_id']==target and r['kind']=='Cấm tiết'}
     available={s['id'] for s in eligible}-blocked
     if len(available)<a['periods']*(3 if p['session']=='Chiều' else 1): issue('Lỗi',label+' – '+a['code']+': không đủ tiết sau khi áp dụng tiết cấm')
     for f in fixed:
      if f['assignment_id']==a['id'] and f['slot_id'] not in available: issue('Lỗi',label+': tiết cố định bị cấm hoặc không phù hợp')
   for t,rows in [('fixed_lessons',fixed),*rules.items()]:
    for r in rows:
     if t=='fixed_lessons' and not c.execute('SELECT 1 FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE a.id=? AND p.periods>0',(r['assignment_id'],)).fetchone(): continue
     try: validate(c,t,dict(r),r['id'])
     except HTTPException as e: issue('Lỗi',r['name']+': '+e.detail)
   import readiness_extra
   readiness_extra.check(c,project,slots,plans,rules,occupied,issue)
   from preflight301 import build_units, check_units
   from afternoon955 import effective_rows, expanded
   aa={a['id']:expanded(a) for a in effective_rows(c,term,c.execute('SELECT a.*,p.class_id,p.subject_id,p.session,p.activity FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE p.term_id=?',(term,))) if a['periods']>0}
   if any(a['session']=='Cả hai' for a in aa.values()): issue('Lỗi','Cần xác định buổi cụ thể trước khi xếp')
   try:
    units,counts=build_units(c,term,aa)
    for msg in check_units(c,project_id,aa,units,counts,{s['id']:s for s in slots if s['activity']!='Không sử dụng'},rules,occupied): issue('Lỗi',msg)
   except HTTPException as e: issue('Lỗi',str(e.detail))
   import double_periods
   double_periods.check(c,project,slots,plans,rules,occupied,issue)
   if c.execute('SELECT 1 FROM groups WHERE term_id=?',(term,)).fetchone(): issue('Cảnh báo','Có nhóm ghép lớp; chưa tích hợp phân công và kiểm tra lịch nhóm.')
  return dict(project=project['name'],slots=len(slots),plans=len(plans),rules=sum(map(len,rules.values())),fixed=len(fixed),issues=issues,ready=not any(i['level']=='Lỗi' for i in issues))
