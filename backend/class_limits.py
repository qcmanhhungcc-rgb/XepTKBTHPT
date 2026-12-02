from collections import defaultdict
from fastapi import HTTPException
import json
LIMITS={'max_session':10,'min_session':10,'max_day':20,'max_run':10,'max_sessions':14,'max_days':7,'max_gap_session':10,'max_gap_week':70,'min_sessions':14,'start_first':1,'no_gap':1}
SOFT={'compact','compact_week','spread','avoid_both','early_finish'}
def init(c):
 c.execute('CREATE TABLE IF NOT EXISTS class_limits (project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE, class_id INTEGER REFERENCES classes(id) ON DELETE CASCADE, config TEXT NOT NULL, PRIMARY KEY(project_id,class_id))')
def load(c,pid):
 init(c)
 return {r[0]:json.loads(r[1]) for r in c.execute('SELECT class_id,config FROM class_limits WHERE project_id=?',(pid,))}
def install(m):
 @m.app.get('/api/class-limits/{pid}')
 def get(pid:int):
  with m.db() as c: return load(c,pid)
 @m.app.post('/api/class-limits/{pid}')
 def save(pid:int,data:dict):
  ids=data.get('class_ids'); config=data.get('config')
  if not isinstance(ids,list) or not ids or any(type(i)!=int for i in ids) or not isinstance(config,dict): raise HTTPException(422,'Dữ liệu không hợp lệ')
  for k,r in config.items():
   if k not in LIMITS and k not in SOFT or not isinstance(r,dict): raise HTTPException(422,'Ràng buộc không hợp lệ')
   if r.get('mode') not in ('hard','soft') or k in SOFT and r['mode']!='soft' or type(r.get('weight'))!=int or not 1<=r['weight']<=100: raise HTTPException(422,'Chế độ hoặc trọng số không hợp lệ')
   if k in LIMITS and (type(r.get('value'))!=int or not (0 if k.startswith('max_gap') else 1)<=r['value']<=LIMITS[k]): raise HTTPException(422,'Giới hạn không hợp lệ: '+k)
  with m.db() as c:
   init(c)
   if not c.execute('SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone(): raise HTTPException(404,'Không tìm thấy phương án')
   for i in set(ids):
    if not c.execute('SELECT 1 FROM classes WHERE id=?',(i,)).fetchone(): raise HTTPException(422,'Lớp học không tồn tại')
    c.execute('INSERT OR REPLACE INTO class_limits VALUES(?,?,?)',(pid,i,json.dumps(config)))
  return {'ok':True}
def apply(model,c,pid,slots,resources,penalties,classes,partial=False,occupied=()):
 from optimization import load as load_profile, quality_config
 weights=load_profile(c,pid)["weights"]
 raw=load(c,pid)
 configs={i:quality_config(cfg,weights,"class") for i,cfg in ((i,raw.get(i,{})) for i in classes)}; groups=defaultdict(dict)
 for sid,s in slots.items(): groups[s['day'],s['session']][s['period']]=sid
 for tid in classes:
  cfg=configs.get(tid,{})
  if not cfg: continue
  sessions=[]; days=defaultdict(list); gaps=[]; day_counts=[]
  def bound(k,expr,upper=True):
   r=cfg.get(k)
   if not r:return
   excess=expr-r['value'] if upper else r['value']-expr
   if r['mode']=='hard':model.Add(excess<=0)
   else:
    v=model.NewIntVar(0,1000,'excess');model.AddMaxEquality(v,[0,excess]);penalties.append(v*r['weight'])
  def active(vs):
   b=model.NewBoolVar('active');model.AddMaxEquality(b,vs or [0]);return b
  for (day,session),positions in groups.items():
   vs=[]
   for n in range(min(positions),max(positions)+1):
    sid=positions.get(n); v=model.NewBoolVar('teach');model.Add(v==1 if (tid,sid) in occupied else v==sum(resources.get(('class_rules',tid,sid),[])));vs.append(v)
   on=active(vs);sessions.append(on);days[day].append((on,sum(vs)))
   if 'start_first' in cfg:
    r=cfg['start_first']; missing=on-(vs[0] if min(positions)==1 else 0)
    if r['mode']=='hard':model.Add(missing==0)
    else:penalties.append(missing*r['weight'])
   if 'early_finish' in cfg:penalties.extend(v*j*cfg['early_finish']['weight'] for j,v in enumerate(vs))
   bound('max_session',sum(vs))
   if not partial and 'min_session' in cfg:
    r=cfg['min_session'];expr=r['value']*on-sum(vs)
    if r['mode']=='hard':model.Add(expr<=0)
    else:
     v=model.NewIntVar(0,1000,'short');model.AddMaxEquality(v,[0,expr]);penalties.append(v*r['weight'])
   if 'max_run' in cfg:
    n=cfg['max_run']['value']+1
    for j in range(len(vs)-n+1):bound('max_run',sum(vs[j:j+n]))
   gs=[]
   if any(k in cfg for k in ('compact','max_gap_session','max_gap_week','no_gap')):
    for j in range(1,len(vs)-1):
     a=active(vs[:j]);b=active(vs[j+1:]);g=model.NewBoolVar('gap');model.Add(g<=a);model.Add(g<=b);model.Add(g<=1-vs[j]);model.Add(g>=a+b-vs[j]-1);gs.append(g)
    gaps.extend(gs);bound('max_gap_session',sum(gs))
    if 'no_gap' in cfg:
     r=cfg['no_gap']
     if r['mode']=='hard':model.Add(sum(gs)==0)
     else:penalties.append(sum(gs)*r['weight'])
    if 'compact' in cfg:penalties.append(sum(gs)*cfg['compact']['weight'])
  bound('min_sessions',sum(sessions),False);bound('max_sessions',sum(sessions));bound('max_gap_week',sum(gaps))
  ons=[]
  for day,entries in days.items():
   on=active([a for a,n in entries]);ons.append(on);n=sum(n for a,n in entries);day_counts.append((on,n));bound('max_day',n)
   if 'avoid_both' in cfg:penalties.append((sum(a for a,n in entries)-on)*cfg['avoid_both']['weight'])
  bound('max_days',sum(ons))
  if 'compact_week' in cfg:penalties.append(sum(sessions)*cfg['compact_week']['weight'])
  if 'spread' in cfg:
   for i,(a,n) in enumerate(day_counts):
    for b,m in day_counts[i+1:]:
     v=model.NewIntVar(0,1000,'imbalance');model.Add(v>=n-m-100*(2-a-b));model.Add(v>=m-n-100*(2-a-b));penalties.append(v*cfg['spread']['weight'])
