"""Subject reserve rules, independent of existing subject limits."""
from collections import defaultdict
from fastapi import HTTPException
import json

def load(c,pid):
 c.execute('CREATE TABLE IF NOT EXISTS reserve_rules (project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE, subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE, config TEXT NOT NULL, PRIMARY KEY(project_id,subject_id))')
 return {r[0]:json.loads(r[1]) for r in c.execute('SELECT subject_id,config FROM reserve_rules WHERE project_id=?',(pid,))}

def install(m):
 @m.app.get('/api/reserve-rules/{pid}')
 def get(pid:int):
  with m.db() as c: return load(c,pid)
 @m.app.post('/api/reserve-rules/{pid}')
 def save(pid:int,data:dict):
  ids=data.get('subject_ids'); cfg=data.get('config')
  if not isinstance(ids,list) or not ids or any(type(i)!=int for i in ids): raise HTTPException(422,'Chọn môn học hợp lệ')
  if cfg is not None and (not isinstance(cfg,dict) or cfg.get('mode') not in ('hard','soft') or type(cfg.get('value'))!=int or not 1<=cfg['value']<=20 or type(cfg.get('weight'))!=int or not 1<=cfg['weight']<=100 or type(cfg.get('present'))!=bool): raise HTTPException(422,'Thiết lập dự phòng không hợp lệ')
  with m.db() as c:
   load(c,pid)
   if not c.execute('SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone(): raise HTTPException(404,'Không tìm thấy phương án')
   for i in set(ids):
    if not c.execute('SELECT 1 FROM subjects WHERE id=?',(i,)).fetchone(): raise HTTPException(422,'Môn không tồn tại')
    if cfg is None: c.execute('DELETE FROM reserve_rules WHERE project_id=? AND subject_id=?',(pid,i))
    else: c.execute('INSERT OR REPLACE INTO reserve_rules VALUES (?,?,?)',(pid,i,json.dumps(cfg)))
  return {'ok':True}

def context(c,pid):
 groups=defaultdict(list)
 for r in c.execute('SELECT id,subject_id,name FROM teachers'): groups[r['subject_id']].append((r['id'],r['name']))
 blocked={(r[0],r[1]) for r in c.execute("SELECT target_id,slot_id FROM teacher_rules WHERE project_id=? AND kind='Cấm tiết'",(pid,))}
 return groups,blocked

def apply(model,c,pid,slots,resources,penalties,partial):
 if partial:return
 configs=load(c,pid); groups,blocked=context(c,pid)
 for sub,cfg in configs.items():
  for sid,s in slots.items():
   lessons=resources.get(('subject_rules',sub,sid),[])
   if not lessons:continue
   active=model.NewBoolVar('reserve_active');model.AddMaxEquality(active,lessons)
   available=[]
   for tid,_ in groups[sub]:
    if (tid,sid) in blocked:continue
    busy=sum(resources.get(('teacher_rules',tid,sid),[]))
    if not cfg['present']:available.append(1-busy);continue
    other=[v for oid,o in slots.items() if oid!=sid and (o['day'],o['session'])==(s['day'],s['session']) for v in resources.get(('teacher_rules',tid,oid),[])]
    if not other:continue
    present=model.NewBoolVar('reserve_present');model.AddMaxEquality(present,other)
    free=model.NewBoolVar('reserve_free');model.Add(free<=present);model.Add(free<=1-busy);model.Add(free>=present-busy);available.append(free)
   deficit=cfg['value']*active-sum(available)
   if cfg['mode']=='hard':model.Add(deficit<=0)
   else:
    short=model.NewIntVar(0,cfg['value'],'reserve_short');model.AddMaxEquality(short,[0,deficit]);penalties.append(short*cfg['weight']*10000)

def assess(c,pid,result,slots):
 if result.get('class_ids') is not None:return []
 configs=load(c,pid);groups,blocked=context(c,pid);busy=set();sessions=defaultdict(set);active=set()
 for r in result['rows']:
  sid=r['slot_id'];s=slots.get(sid)
  if not s:continue
  tid=r['teacher_id'];busy.add((tid,sid));sessions[tid,s['day'],s['session']].add(sid);active.add((r['subject_id'],sid))
 out=[]
 for sub,sid in sorted(active):
  cfg=configs.get(sub)
  if not cfg:continue
  s=slots[sid];names=[name for tid,name in groups[sub] if (tid,sid) not in busy and (tid,sid) not in blocked and (not cfg['present'] or sessions[tid,s['day'],s['session']]-{sid})]
  out.append(dict(subject_id=sub,slot_id=sid,slot=s['name'],available=names,required=cfg['value'],mode=cfg['mode'],short=max(0,cfg['value']-len(names))))
 return out

def issues(rows):
 return [f"Thiếu GV dự phòng môn ID {r['subject_id']} tại {r['slot']} (vị trí {r['slot_id']}): thiếu {r['short']}" for r in rows if r['short'] and r['mode']=='hard']
