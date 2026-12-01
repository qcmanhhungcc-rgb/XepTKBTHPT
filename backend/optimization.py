import json
from fastapi import HTTPException
KEYS=('teacher','class','subject','position','teacher_compact','teacher_compact_week','teacher_spread','class_compact','class_spread','subject_spread')
DEFAULT={k:100 for k in KEYS}
PRESETS={'balanced':DEFAULT,'teacher':dict(DEFAULT,teacher=100,**{'class':65,'subject':65,'teacher_compact':100}),'student':dict(DEFAULT,teacher=60,**{'class':100,'subject':100}),'compact':dict(DEFAULT,teacher_compact_week=100,teacher_spread=0,teacher_compact=90,**{'class':65,'subject':65}),'spread':dict(DEFAULT,teacher_compact_week=0,teacher_spread=100,class_spread=100,subject_spread=100,teacher_compact=50)}
# Neutral coefficients are 100; presets only attenuate competing objectives.
PRESETS['compact'].update(teacher=100,position=70)
PRESETS['spread'].update(position=70)
def load(c,pid):
 c.execute('CREATE TABLE IF NOT EXISTS optimization_profiles (project_id INTEGER PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE, config TEXT NOT NULL)')
 r=c.execute('SELECT config FROM optimization_profiles WHERE project_id=?',(pid,)).fetchone()
 return json.loads(r[0]) if r else {'preset':'balanced','weights':DEFAULT.copy()}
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
