from fastapi import HTTPException
from uuid import uuid4
TABLES={'teachers':'teacher_rules','classes':'class_rules','subjects':'subject_rules','rooms':'room_rules'}
KINDS={'blocked':'Cấm tiết','avoid':'Hạn chế tiết','prefer':'Ưu tiên tiết','must_teach':'Bắt buộc dạy'}
def install(m):
 @m.app.put('/api/rule-matrix/{project_id}/{target}/{target_id}')
 def save(project_id:int,target:str,target_id:int,data:dict):
  if target not in TABLES: raise HTTPException(422,'Đối tượng không hợp lệ')
  table=TABLES[target]
  with m.db() as c:
   c.execute('BEGIN IMMEDIATE')
   project=c.execute('SELECT * FROM projects WHERE id=?',(project_id,)).fetchone()
   if not project or not c.execute(f'SELECT 1 FROM {target} WHERE id=?',(target_id,)).fetchone(): raise HTTPException(404,'Không tìm thấy phương án hoặc đối tượng')
   changes=data.get('changes')
   if not isinstance(changes,list) or len(changes)>10000: raise HTTPException(422,'Danh sách thay đổi không hợp lệ')
   seen=set()
   for item in changes:
    if not isinstance(item,dict): raise HTTPException(422,'Ô ràng buộc không hợp lệ')
    slot=item.get('slot_id'); state=item.get('state')
    if type(slot) is not int or slot in seen: raise HTTPException(422,'Vị trí không hợp lệ hoặc trùng lặp')
    seen.add(slot)
    mode_id=item.get('mode_id')
    if mode_id is not None:
     mode=c.execute('SELECT * FROM operation_modes WHERE id=?',(mode_id,)).fetchone()
     scope={'teachers':'Giáo viên','classes':'Lớp học','subjects':'Môn học','rooms':'Phòng học'}[target]
     if not mode or mode['scope'] not in ('Tất cả',scope): raise HTTPException(422,'Chế độ không phù hợp đối tượng')
     state={'Tự do':'free','Cấm tiết':'blocked','Hạn chế tiết':'avoid','Ưu tiên tiết':'prefer','Bắt buộc dạy':'must_teach'}.get(mode['behavior'])
    if state=='must_teach' and target!='teachers': raise HTTPException(422,'Bắt buộc dạy chỉ áp dụng giáo viên')
    if state not in ('free',*KINDS) or not c.execute('SELECT 1 FROM slots WHERE id=? AND term_id=?',(slot,project['term_id'])).fetchone(): raise HTTPException(422,'Trạng thái hoặc vị trí không hợp lệ')
    c.execute(f'DELETE FROM {table} WHERE project_id=? AND target_id=? AND slot_id=?',(project_id,target_id,slot))
    if state!='free':
     d=dict(code='RB-'+uuid4().hex,name=mode['name'] if mode_id is not None else KINDS[state],mode_id=mode_id,project_id=project_id,target_id=target_id,slot_id=slot,kind=KINDS[state],limit_value=None,weight=item.get('weight',80) if state in ('avoid','prefer') else None)
     m.insert(c,table,m.clean(table,d))
  return {'message':'Đã lưu ma trận ràng buộc'}
 @m.app.post('/api/rule-matrix/{project_id}/{target}/{target_id}/copy')
 def copy(project_id:int,target:str,target_id:int,data:dict):
  if target not in TABLES: raise HTTPException(422,'Đối tượng không hợp lệ')
  table=TABLES[target]; policy=data.get('policy','merge')
  if policy not in ('merge','replace'): raise HTTPException(422,'Cách áp dụng không hợp lệ')
  with m.db() as c:
   c.execute('BEGIN IMMEDIATE')
   project=c.execute('SELECT term_id FROM projects WHERE id=?',(project_id,)).fetchone()
   valid={r[0] for r in c.execute(f'SELECT id FROM {target}')}
   if not project or target_id not in valid: raise HTTPException(404,'Không tìm thấy nguồn')
   ids=data.get('ids')
   if not isinstance(ids,list) or not ids or any(type(i) is not int or i not in valid or i==target_id for i in ids): raise HTTPException(422,'Danh sách đích không hợp lệ')
   ids=set(ids)
   rows=list(c.execute(f'SELECT r.* FROM {table} r JOIN slots s ON s.id=r.slot_id WHERE r.project_id=? AND r.target_id=? AND s.term_id=?',(project_id,target_id,project[0])))
   if not data.get('include_must_teach'): rows=[r for r in rows if r['kind']!='Bắt buộc dạy']
   if not rows and policy=='merge': raise HTTPException(422,'Ma trận nguồn không có ràng buộc để sao chép')
   count=0
   for dest in ids:
    if policy=='replace':
     c.execute(f'DELETE FROM {table} WHERE project_id=? AND target_id=? AND slot_id IN (SELECT id FROM slots WHERE term_id=?)'+('' if data.get('include_must_teach') else " AND kind!='Bắt buộc dạy'"),(project_id,dest,project[0]))
    for r in rows:
     if not data.get('include_must_teach') and c.execute(f"SELECT 1 FROM {table} WHERE project_id=? AND target_id=? AND slot_id=? AND kind='Bắt buộc dạy'",(project_id,dest,r['slot_id'])).fetchone(): continue
     c.execute(f'DELETE FROM {table} WHERE project_id=? AND target_id=? AND slot_id=?',(project_id,dest,r['slot_id']))
     d={k:r[k] for k in m.fields(table)};d.update(code='RB-'+uuid4().hex,target_id=dest)
     m.insert(c,table,m.clean(table,d));count+=1
  return {'message':f'Đã áp dụng {count} ràng buộc cho {len(ids)} đối tượng','count':count}
