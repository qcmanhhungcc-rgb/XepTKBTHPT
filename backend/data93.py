"""Local data management; destructive restore is deliberately offline."""
import json, sqlite3, re, os
from contextlib import closing
from datetime import datetime
from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import FileResponse
import timeframe
import logging
from backup403 import prune_auto, verify
from database import connection

KEYS={'teacherOrder','project','tkb092.compact','tkb092.wide'}
def allowed(k): return k in KEYS or bool(re.fullmatch(r'(vnedu-map-|tkb-export84-)\d+(-default)?',k))
def install(m):
 def audit(action,name=''):
  with m.db() as c: c.execute('INSERT INTO data93_log(action,name,created) VALUES(?,?,?)',(action,name,datetime.now().isoformat(timespec='seconds')))
 def save_settings(c,settings):
  if not isinstance(settings,dict) or len(json.dumps(settings,ensure_ascii=False).encode())>2_000_000 or any(not allowed(k) or not isinstance(v,str) for k,v in settings.items()): raise HTTPException(422,'Cấu hình không hợp lệ')
  c.execute('DELETE FROM data93_settings');c.executemany('INSERT INTO data93_settings(key,value) VALUES(?,?)',settings.items())
 def file(name):
  if not re.fullmatch(r'[A-Za-z0-9_-]+\.sqlite3',name): raise HTTPException(400,'Tên bản sao không hợp lệ')
  p=m.DB.parent/'backups'/name
  if not p.is_file() or p.is_symlink(): raise HTTPException(404,'Không tìm thấy bản sao')
  return p
 @m.app.on_event('startup')
 def startup():
  with m.db() as c:
   c.execute('CREATE TABLE IF NOT EXISTS data93_settings(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
   c.execute('CREATE TABLE IF NOT EXISTS data93_log(id INTEGER PRIMARY KEY,action TEXT,name TEXT,created TEXT)')
  p=m.DB.parent/'backups'; today=datetime.now().strftime('%Y%m%d')
  try:
   valid=False
   for candidate in p.glob('edu_auto_'+today+'_*.sqlite3'):
    if candidate.is_symlink(): continue
    try:
     with connection(candidate.resolve().as_uri()+'?mode=ro',uri=True) as c: verify(c)
     valid=True;break
    except (OSError,sqlite3.Error,ValueError): continue
   if not valid:
    dest=timeframe.backup(m,kind='auto');audit('Sao lưu khi khởi động',Path(dest).name)
   for name in prune_auto(p): audit('Dọn bản sao tự động',name)
  except (OSError,sqlite3.Error,ValueError,HTTPException) as e:
   logging.getLogger(__name__).exception('Sao lưu tự động thất bại')
   try: audit('Sao lưu tự động thất bại',str(e))
   except Exception: logging.getLogger(__name__).exception('Không thể ghi nhật ký sao lưu')
 @m.app.get('/api/data93/info')
 def info():
  with m.db() as c:
   duplicates={}
   for t in ('teachers','classes','subjects'):
    groups={}
    for r in c.execute('SELECT id,name FROM '+t): groups.setdefault(' '.join(r['name'].casefold().split()),[]).append(r['id'])
    duplicates[t]=[{'name':k,'ids':v} for k,v in groups.items() if len(v)>1]
   return {'files':[{'name':p.name,'size':p.stat().st_size,'date':datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec='seconds')} for p in sorted((m.DB.parent/'backups').glob('*.sqlite3'),reverse=True) if p.is_file() and not p.is_symlink()], 'duplicates':duplicates,'log':[dict(r) for r in c.execute('SELECT * FROM data93_log ORDER BY id DESC LIMIT 100')], 'settings':dict(c.execute('SELECT key,value FROM data93_settings').fetchall())}
 @m.app.post('/api/data93/backup')
 def backup(settings:dict):
  with m.db() as c: save_settings(c,settings)
  dest=timeframe.backup(m);audit('Sao lưu thủ công',Path(dest).name);return {'name':Path(dest).name}
 @m.app.get('/api/data93/download/{name}')
 def download(name:str): return FileResponse(file(name),filename=name,media_type='application/octet-stream')
 @m.app.delete('/api/data93/backup/{name}')
 def delete(name:str,confirm:bool=False):
  if not confirm: raise HTTPException(422,'Cần xác nhận')
  file(name).unlink();audit('Xóa bản sao',name);return {'ok':True}
