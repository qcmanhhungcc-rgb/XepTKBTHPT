from database import connection
from datetime import datetime
import sqlite3, uuid
from fastapi import HTTPException
from pydantic import BaseModel, Field

class Change(BaseModel):
 day:int=Field(ge=2,le=8)
 session:str
 period:int=Field(ge=1,le=5)
 activity:str
class Config(BaseModel):
 term_id:int=Field(gt=0)
 fill:bool=False
 normalize:bool=False
 changes:list[Change]=Field(default_factory=list,max_length=70)

def backup(m, kind='manual'):
 from backup403 import snapshot
 if kind not in ('manual','auto','before_restore','before_timeframe'): raise ValueError('Loại sao lưu không hợp lệ')
 path=m.DB.parent/'backups'; path.mkdir(parents=True,exist_ok=True)
 prefix={'manual':'edu','auto':'edu_auto','before_restore':'before_restore','before_timeframe':'before_timeframe'}[kind]
 dest=path/(prefix+'_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8]+'.sqlite3')
 try: snapshot(m.DB,dest)
 except (OSError,sqlite3.Error,ValueError) as e: raise HTTPException(500,'Không thể sao lưu CSDL: '+str(e)) from e
 return str(dest)

def install(m):
 @m.app.get('/api/data-info')
 def info():
  with m.db() as c:
   counts={t:c.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in m.SCHEMA}
   integrity=c.execute('PRAGMA integrity_check').fetchone()[0]
   fk=len(c.execute('PRAGMA foreign_key_check').fetchall())
  return dict(path=str(m.DB.resolve()),counts=counts,integrity=integrity,foreign_key_errors=fk,backups=sorted([str(p) for p in (m.DB.parent/'backups').glob('*.sqlite3')],reverse=True))
 @m.app.post('/api/data-backup')
 def save(): return {'path':backup(m)}
 @m.app.post('/api/timeframe')
 def configure(cfg:Config):
  changes={(x.day,x.session,x.period):x.activity for x in cfg.changes}
  if len(changes)!=len(cfg.changes) or any(s not in ('Sáng','Chiều') or a not in m.ACTIVITIES+['Linh hoạt','Không sử dụng'] for (d,s,p),a in changes.items()): raise HTTPException(422,'Ô hoặc loại hình không hợp lệ')
  with m.db() as c:
   if not c.execute('SELECT 1 FROM terms WHERE id=?',(cfg.term_id,)).fetchone(): raise HTTPException(404,'Không tìm thấy học kỳ')
   path=backup(m,kind='before_timeframe')
   c.execute('BEGIN IMMEDIATE')
   rows=list(c.execute('SELECT * FROM slots WHERE term_id=?',(cfg.term_id,)))
   old={(r['day'],r['session'],r['period']):r for r in rows}
   if len(old)!=len(rows): raise HTTPException(409,'Có vị trí trùng, cần kiểm tra trước')
   keys=set(changes)
   if cfg.fill: keys.update((d,s,p) for d in range(2,9) for s in ('Sáng','Chiều') for p in range(1,6))
   if cfg.normalize: keys.update(old)
   added=updated=0
   for d,s,p in sorted(keys):
    k=(d,s,p); r=old.get(k); name=f'{"Chủ nhật" if d==8 else "Thứ "+str(d)} {s.lower()} tiết {p}'
    if r:
     activity=changes.get(k,r['activity'])
     if activity!=r['activity']:
      conflict=c.execute('SELECT 1 FROM fixed_lessons f JOIN assignments a ON a.id=f.assignment_id JOIN plans p ON p.id=a.plan_id WHERE f.slot_id=? AND p.activity!=?',(r['id'],activity)).fetchone()
      must=c.execute("SELECT 1 FROM teacher_rules WHERE slot_id=? AND kind='Bắt buộc dạy'",(r['id'],)).fetchone()
      if (conflict and activity!='Linh hoạt') or (activity=='Không sử dụng' and must): raise HTTPException(409,name+': xung đột tiết cố định hoặc bắt buộc dạy')
     newname=name if cfg.normalize else r['name']
     if newname!=r['name'] or activity!=r['activity']:
      c.execute('UPDATE slots SET name=?,activity=? WHERE id=?',(newname,activity,r['id']));updated+=1
    else:
     code=f'HK{cfg.term_id}-T{d}-{ "S" if s=="Sáng" else "C"}{p}'
     if c.execute('SELECT 1 FROM slots WHERE code=?',(code,)).fetchone(): code+='-'+uuid.uuid4().hex[:8]
     c.execute('INSERT INTO slots(code,name,term_id,day,session,period,activity) VALUES(?,?,?,?,?,?,?)',(code,name,cfg.term_id,d,s,p,changes.get(k,'Không sử dụng')));added+=1
  return dict(added=added,updated=updated,backup=path)
