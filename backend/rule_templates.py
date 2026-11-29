import json
from fastapi import HTTPException
import teacher_limits, class_limits, subject_limits
KINDS={'teacher':(teacher_limits,'teachers'),'class':(class_limits,'classes'),'subject':(subject_limits,'subjects')}
def init(c):
 c.execute('CREATE TABLE IF NOT EXISTS rule_templates (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL, config TEXT NOT NULL, UNIQUE(kind,name))')
def install(m):
 def kind(k):
  if k not in KINDS: raise HTTPException(422,'Loại ràng buộc không hợp lệ')
  return KINDS[k]
 def project(c,p):
  if type(p)!=int or not c.execute('SELECT 1 FROM projects WHERE id=?',(p,)).fetchone():raise HTTPException(422,'Phương án không tồn tại')
 @m.app.get('/api/rule-templates/{k}')
 def listing(k:str):
  kind(k)
  with m.db() as c:
   init(c);return [dict(id=r[0],name=r[1],config=json.loads(r[2])) for r in c.execute('SELECT id,name,config FROM rule_templates WHERE kind=? ORDER BY name',(k,))]
 @m.app.post('/api/rule-templates/{k}')
 def create(k:str,d:dict):
  mod,_=kind(k);name=str(d.get('name','')).strip()
  if not name:raise HTTPException(422,'Nhập tên mẫu')
  with m.db() as c:
   init(c);project(c,d.get('project'));cfg=mod.load(c,d['project']).get(d.get('source'))
   if cfg is None:raise HTTPException(422,'Đối tượng chưa có cấu hình')
   if c.execute('SELECT 1 FROM rule_templates WHERE kind=? AND name=?',(k,name)).fetchone():raise HTTPException(409,'Tên mẫu đã tồn tại')
   c.execute('INSERT INTO rule_templates(kind,name,config) VALUES(?,?,?)',(k,name,json.dumps(cfg)))
  return {'ok':True}
 @m.app.put('/api/rule-templates/{k}/{i}')
 def rename(k:str,i:int,d:dict):
  kind(k);name=str(d.get('name','')).strip()
  if not name:raise HTTPException(422,'Nhập tên mẫu')
  with m.db() as c:
   init(c)
   if c.execute('SELECT 1 FROM rule_templates WHERE kind=? AND name=? AND id!=?',(k,name,i)).fetchone():raise HTTPException(409,'Tên mẫu đã tồn tại')
   if not c.execute('UPDATE rule_templates SET name=? WHERE kind=? AND id=?',(name,k,i)).rowcount:raise HTTPException(404,'Không tìm thấy mẫu')
  return {'ok':True}
 @m.app.delete('/api/rule-templates/{k}/{i}')
 def delete(k:str,i:int):
  kind(k)
  with m.db() as c:
   init(c);c.execute('DELETE FROM rule_templates WHERE kind=? AND id=?',(k,i))
  return {'ok':True}
 @m.app.post('/api/rule-copy/{k}')
 def copy(k:str,d:dict):
  mod,table=kind(k);pid=d.get('project');ids=d.get('ids');mode=d.get('mode')
  if not isinstance(ids,list) or not ids or any(type(i)!=int for i in ids) or mode not in ('merge','replace'):raise HTTPException(422,'Dữ liệu không hợp lệ')
  with m.db() as c:
   init(c);project(c,pid);old=mod.load(c,pid)
   if d.get('template') is not None:
    r=c.execute('SELECT config FROM rule_templates WHERE kind=? AND id=?',(k,d['template'])).fetchone();cfg=json.loads(r[0]) if r else None
   else:
    project(c,d.get('source_project'));cfg=mod.load(c,d['source_project']).get(d.get('source'))
   if cfg is None:raise HTTPException(422,'Nguồn chưa có cấu hình')
   changes=[]
   for i in sorted(set(ids)):
    if not c.execute(f'SELECT 1 FROM {table} WHERE id=?',(i,)).fetchone():raise HTTPException(422,'Đối tượng không tồn tại')
    before=old.get(i,{});after={**before,**cfg} if mode=='merge' else cfg
    changes.append(dict(id=i,before=before,after=after))
   if d.get('confirm') is True:
    if d.get('expected')!=changes:raise HTTPException(409,'Dữ liệu đã thay đổi, xem trước lại')
    for r in changes:c.execute(f'INSERT OR REPLACE INTO {k}_limits VALUES(?,?,?)',(pid,r['id'],json.dumps(r['after'])))
   return changes
