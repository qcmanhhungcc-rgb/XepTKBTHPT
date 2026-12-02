import json
from fastapi import HTTPException
KEYS=('teacher','class','subject','position','teacher_compact','teacher_compact_week','teacher_spread','class_compact','class_spread','subject_spread')
# Group multipliers remain neutral; six user priorities map to existing criteria.
DEFAULT=dict.fromkeys(KEYS,100)
DEFAULT.update(position=60,teacher_compact_week=80,teacher_spread=70,class_spread=70,subject_spread=90)
PRESETS={'balanced':DEFAULT.copy(),
 'teacher':dict(DEFAULT,position=90,teacher_compact_week=100,teacher_spread=60,class_compact=90,class_spread=60,subject_spread=75),
 'student':dict(DEFAULT,position=50,teacher_compact=70,teacher_compact_week=40,teacher_spread=100,class_spread=100,subject_spread=100),
 'compact':dict(DEFAULT,teacher_compact_week=100,teacher_spread=0,teacher_compact=90,position=70),
 'spread':dict(DEFAULT,teacher_compact_week=0,teacher_spread=100,class_spread=100,subject_spread=100,teacher_compact=50,position=70)}

def quality_config(config,weights,group):
 # Explicit rules take precedence; implicit soft defaults never override hard rules.
 cfg={k:dict(r) for k,r in config.items()}
 keys={'teacher':('compact','compact_week','spread'),'class':('compact','spread'),'subject':('spread',)}[group]
 for k in keys:
  if weights.get(group+'_'+k,100) and weights[group]:
   cfg.setdefault(k,{'mode':'soft','weight':1})
 return scale(cfg,weights,group)

def load(c,pid):
 c.execute('CREATE TABLE IF NOT EXISTS optimization_profiles (project_id INTEGER PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE, config TEXT NOT NULL)')
 r=c.execute('SELECT config FROM optimization_profiles WHERE project_id=?',(pid,)).fetchone()
 if not r:return {'preset':'balanced','weights':DEFAULT.copy()}
 data=json.loads(r[0])
 if data['preset'] in PRESETS and data['weights']!=PRESETS[data['preset']]:
  data={**data,'preset':'custom'}
 return data
def scale(config,weights,group):
 return {k:{**r,'weight':r['weight']*weights[group]*weights.get(group+'_'+k,100)} if r['mode']=='soft' else r for k,r in config.items()}
def install(m):
 @m.app.get('/api/optimization/{pid}')
 def get(pid:int):
  with m.db() as c:
   if not c.execute('SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone():raise HTTPException(404,'Không tìm thấy phương án')
   return {**load(c,pid),'presets':PRESETS}
 @m.app.put('/api/optimization/{pid}')
 def save(pid:int,data:dict):
  w=data.get('weights'); p=data.get('preset')
  if p not in (*PRESETS,'custom') or not isinstance(w,dict) or set(w)!=set(KEYS) or any(type(v)!=int or not 0<=v<=100 for v in w.values()):raise HTTPException(422,'Trọng số không hợp lệ')
  if p!='custom' and w!=PRESETS[p]:raise HTTPException(422,'Cấu hình không khớp mẫu')
  with m.db() as c:
   if not c.execute('SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone():raise HTTPException(404,'Không tìm thấy phương án')
   load(c,pid);c.execute('INSERT OR REPLACE INTO optimization_profiles VALUES (?,?)',(pid,json.dumps({'preset':p,'weights':w})))
  return {'ok':True}
