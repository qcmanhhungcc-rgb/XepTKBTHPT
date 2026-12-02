from collections import defaultdict
from fastapi import HTTPException
import json
LIMITS={'max_session':10,'max_day':20,'min_days':7,'max_days':7,'min_distance':7}
SOFT={'early','late','spread'}
def init(c):
 c.execute('CREATE TABLE IF NOT EXISTS subject_limits (project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE, subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE, config TEXT NOT NULL, PRIMARY KEY(project_id,subject_id))')
def load(c,pid):
 init(c)
 return {r[0]:json.loads(r[1]) for r in c.execute('SELECT subject_id,config FROM subject_limits WHERE project_id=?',(pid,))}
def install(m):
 @m.app.get('/api/subject-limits/{pid}')
 def get(pid:int):
  with m.db() as c: return load(c,pid)
 @m.app.post('/api/subject-limits/{pid}')
 def save(pid:int,data:dict):
  ids=data.get('subject_ids'); config=data.get('config')
  if not isinstance(ids,list) or not ids or any(type(i)!=int for i in ids) or not isinstance(config,dict): raise HTTPException(422,'Dữ liệu không hợp lệ')
  for k,r in config.items():
   if k not in LIMITS and k not in SOFT or not isinstance(r,dict): raise HTTPException(422,'Ràng buộc không hợp lệ')
   if r.get('mode') not in ('hard','soft') or k in SOFT and r['mode']!='soft' or type(r.get('weight'))!=int or not 1<=r['weight']<=100: raise HTTPException(422,'Chế độ hoặc trọng số không hợp lệ')
   if k in LIMITS and (type(r.get('value'))!=int or not (0 if k.startswith('max_gap') else 1)<=r['value']<=LIMITS[k]): raise HTTPException(422,'Giới hạn không hợp lệ: '+k)
  with m.db() as c:
   init(c)
   if not c.execute('SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone(): raise HTTPException(404,'Không tìm thấy phương án')
   for i in set(ids):
    if not c.execute('SELECT 1 FROM subjects WHERE id=?',(i,)).fetchone(): raise HTTPException(422,'Môn học không tồn tại')
    c.execute('INSERT OR REPLACE INTO subject_limits VALUES(?,?,?)',(pid,i,json.dumps(config)))
  return {'ok':True}
def apply(model,c,pid,slots,x,units,aa,penalties):
 from optimization import load as load_profile, quality_config
 weights=load_profile(c,pid)["weights"]
 raw=load(c,pid)
 configs={i:quality_config(cfg,weights,"subject") for i,cfg in ((i,raw.get(i,{})) for i in {a["subject_id"] for a in aa.values()})}
 groups=defaultdict(lambda:defaultdict(list))
 for (u,sid),v in x.items():
  slot=slots[sid]
  for cl,sub in {(aa[i]['class_id'],aa[i]['subject_id']) for i in units[u]}:
   if sub in configs and configs[sub]:groups[cl,sub][slot['day'],slot['session']].append((slot['period'],v))
 for (cl,sub),sessions in groups.items():
  cfg=configs[sub]; days=defaultdict(list)
  def bound(k,expr,upper=True):
   r=cfg.get(k)
   if not r:return
   excess=expr-r['value'] if upper else r['value']-expr
   if r['mode']=='hard':model.Add(excess<=0)
   else:
    v=model.NewIntVar(0,1000,'subject_excess');model.AddMaxEquality(v,[0,excess]);penalties.append(v*r['weight'])
  for (day,session),entries in sessions.items():
   vs=[v for n,v in entries];days[day].extend(vs);bound('max_session',sum(vs))
   last=max(s['period'] for s in slots.values() if s['day']==day and s['session']==session)
   for n,v in entries:
    if 'early' in cfg:penalties.append(v*(n-1)*cfg['early']['weight'])
    if 'late' in cfg:penalties.append(v*(last-n)*cfg['late']['weight'])
  active={}
  for day,vs in days.items():
   bound('max_day',sum(vs));on=model.NewBoolVar('subject_day');model.AddMaxEquality(on,vs);active[day]=on
  bound('min_days',sum(active.values()),False);bound('max_days',sum(active.values()))
  for day,a in active.items():
   for other,b in active.items():
    if other<=day:continue
    distance=other-day
    r=cfg.get('min_distance')
    if r and distance<r['value']:
     if r['mode']=='hard':model.Add(a+b<=1)
     else:
      both=model.NewBoolVar('subject_close');model.Add(both<=a);model.Add(both<=b);model.Add(both>=a+b-1);penalties.append(both*(r['value']-distance)*r['weight'])
    if 'spread' in cfg and distance<=2:
     both=model.NewBoolVar('subject_spread');model.Add(both<=a);model.Add(both<=b);model.Add(both>=a+b-1);penalties.append(both*(3-distance)*cfg['spread']['weight'])
  if 'spread' in cfg:
   # Prefer distinct teaching days as well as avoiding adjacent days.
   penalties.append(-3*sum(active.values())*cfg['spread']['weight'])
