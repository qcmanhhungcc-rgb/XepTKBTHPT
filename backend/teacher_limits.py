from collections import defaultdict
from fastapi import HTTPException
import json
LIMITS={'avoid_overload':10,'max_session':10,'min_session':10,'max_day':20,'max_run':10,'max_sessions':14,'max_days':7,'max_gap_session':10,'max_gap_week':70}
SOFT={'compact','compact_week','spread','avoid_both','avoid_single','avoid_overload'}
def init(c):
 c.execute('CREATE TABLE IF NOT EXISTS teacher_limits (project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE, teacher_id INTEGER REFERENCES teachers(id) ON DELETE CASCADE, config TEXT NOT NULL, PRIMARY KEY(project_id,teacher_id))')
def load(c,pid):
 init(c)
 return {r[0]:json.loads(r[1]) for r in c.execute('SELECT teacher_id,config FROM teacher_limits WHERE project_id=?',(pid,))}
def install(m):
 @m.app.get('/api/teacher-limits/{pid}')
 def get(pid:int):
  with m.db() as c: return load(c,pid)
 @m.app.post('/api/teacher-limits/{pid}')
 def save(pid:int,data:dict):
  ids=data.get('teacher_ids'); config=data.get('config')
  if not isinstance(ids,list) or not ids or any(type(i)!=int for i in ids) or not isinstance(config,dict): raise HTTPException(422,'Dữ liệu không hợp lệ')
  from constraint_catalog502 import validate_limits
  validate_limits(config,LIMITS,SOFT)
  with m.db() as c:
   init(c)
   if not c.execute('SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone(): raise HTTPException(404,'Không tìm thấy phương án')
   for i in set(ids):
    if not c.execute('SELECT 1 FROM teachers WHERE id=?',(i,)).fetchone(): raise HTTPException(422,'Giáo viên không tồn tại')
    c.execute('INSERT OR REPLACE INTO teacher_limits VALUES(?,?,?)',(pid,i,json.dumps(config)))
  return {'ok':True}
def apply(model,c,pid,slots,resources,penalties,teachers,partial=False):
 from optimization import load as load_profile, quality_config
 weights=load_profile(c,pid)["weights"]
 raw=load(c,pid)
 configs={i:quality_config(cfg,weights,"teacher") for i,cfg in ((i,raw.get(i,{})) for i in teachers)}; groups=defaultdict(dict)
 for sid,s in slots.items(): groups[s['day'],s['session']][s['period']]=sid
 for tid in teachers:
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
    sid=positions.get(n); v=model.NewBoolVar('teach');model.Add(v==sum(resources.get(('teacher_rules',tid,sid),[])));vs.append(v)
   on=active(vs);sessions.append(on);days[day].append((on,sum(vs)))
   bound('max_session',sum(vs))
   if not partial:bound('avoid_overload',sum(vs))
   if 'avoid_single' in cfg and not partial:
    single=model.NewBoolVar('single_session')
    model.Add(sum(vs)==1).OnlyEnforceIf(single)
    model.Add(sum(vs)!=1).OnlyEnforceIf(single.Not())
    penalties.append(single*cfg['avoid_single']['weight'])
   if not partial and 'min_session' in cfg:
    r=cfg['min_session'];expr=r['value']*on-sum(vs)
    if r['mode']=='hard':model.Add(expr<=0)
    else:
     v=model.NewIntVar(0,1000,'short');model.AddMaxEquality(v,[0,expr]);penalties.append(v*r['weight'])
   if 'max_run' in cfg:
    n=cfg['max_run']['value']+1
    for j in range(len(vs)-n+1):bound('max_run',sum(vs[j:j+n]))
   gs=[]
   if any(k in cfg for k in ('compact','max_gap_session','max_gap_week')):
    for j in range(1,len(vs)-1):
     a=active(vs[:j]);b=active(vs[j+1:]);g=model.NewBoolVar('gap');model.Add(g<=a);model.Add(g<=b);model.Add(g<=1-vs[j]);model.Add(g>=a+b-vs[j]-1);gs.append(g)
    gaps.extend(gs);bound('max_gap_session',sum(gs))
    if 'compact' in cfg:penalties.append(sum(gs)*cfg['compact']['weight'])
  bound('max_sessions',sum(sessions));bound('max_gap_week',sum(gaps))
  ons=[]
  for day,entries in days.items():
   on=active([a for a,n in entries]);ons.append(on);n=sum(n for a,n in entries);day_counts.append((on,n));bound('max_day',n)
   if 'avoid_both' in cfg:penalties.append((sum(a for a,n in entries)-on)*cfg['avoid_both']['weight'])
  bound('max_days',sum(ons))
  if 'compact_week' in cfg:penalties.append(sum(sessions)*cfg['compact_week']['weight'])
  if 'spread' in cfg and day_counts and not partial:
   # Normalized active-day imbalance.
   from teacher_objective100 import add_daily_balance
   penalties.append(add_daily_balance(model,day_counts)*cfg['spread']['weight'])
