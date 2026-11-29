"""Validated local SQLite backup import and exclusive restore."""
import sqlite3, re, uuid, os
from contextlib import closing
from datetime import datetime
from fastapi import HTTPException, UploadFile, File
from fastapi.responses import JSONResponse
import timeframe

LIMIT=200*1024*1024

def signature(c):
    return {r[0]:tuple(tuple(x)[1:6] for x in c.execute('PRAGMA table_info('+ '"'+r[0].replace('"','""')+'"'+')')) for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}

def validate(path, live):
    try:
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as c, closing(sqlite3.connect(live)) as current:
            c.execute('PRAGMA trusted_schema=OFF')
            if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('CSDL không toàn vẹn')
            if signature(c)!=signature(current): raise ValueError('Cấu trúc CSDL không tương thích với phiên bản hiện tại')
            def objects(db): return set(db.execute("SELECT type,name,tbl_name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"))
            if objects(c)!=objects(current): raise ValueError('Định nghĩa CSDL không tương thích')
            if c.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('CSDL có lỗi liên kết dữ liệu')
            return {t:c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('teachers','classes','plans','assignments','projects')}
    except (sqlite3.Error,ValueError) as e: raise HTTPException(422,'Không thể sử dụng bản sao: '+str(e))

def restore(m,path):
    counts=validate(path,m.DB)
    saved=timeframe.backup(m)
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(m.DB,timeout=10)) as dst:
        src.backup(dst)
    return {'counts':counts,'safety_backup':os.path.basename(saved)}

def install(m):
    active=0
    restoring=False
    @m.app.middleware('http')
    async def exclusive(request,call_next):
        nonlocal active,restoring
        is_restore=request.url.path=='/api/backup97/restore' and request.method=='POST'
        if restoring or (is_restore and active): return JSONResponse({'detail':'Đang có thao tác dữ liệu. Hãy đóng các tab khác và thử lại.'},status_code=409)
        if is_restore: restoring=True
        active+=1
        try: return await call_next(request)
        finally:
            active-=1
            if is_restore: restoring=False
    def locate(name):
        if not re.fullmatch(r'[A-Za-z0-9_-]+\.sqlite3',name): raise HTTPException(400,'Tên bản sao không hợp lệ')
        p=m.DB.parent/'backups'/name
        if not p.is_file() or p.is_symlink(): raise HTTPException(404,'Không tìm thấy bản sao')
        return p
    @m.app.post('/api/backup97/import')
    def upload(file:UploadFile=File(...)):
        folder=m.DB.parent/'backups';folder.mkdir(exist_ok=True)
        name='import_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8]+'.sqlite3'
        tmp=folder/(name+'.tmp')
        try:
            size=0
            with tmp.open('xb') as out:
                while chunk:=file.file.read(1024*1024):
                    size+=len(chunk)
                    if size>LIMIT: raise HTTPException(413,'Tệp vượt quá 200 MB')
                    out.write(chunk)
            counts=validate(tmp,m.DB);tmp.rename(folder/name)
            return {'name':name,'counts':counts}
        finally: tmp.unlink(missing_ok=True)
    @m.app.get('/api/backup97/check/{name}')
    def check(name:str): return {'counts':validate(locate(name),m.DB)}
    @m.app.post('/api/backup97/restore')
    def apply(body:dict):
        if body.get('confirm')!='PHUC HOI': raise HTTPException(422,'Cần xác nhận phục hồi')
        return restore(m,locate(str(body.get('name',''))))
