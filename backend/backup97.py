"""Validated local SQLite backup import and exclusive restore."""
import sqlite3, re, uuid, os, tempfile
from pathlib import Path
from database import connection
from migrations import check_version
from datetime import datetime
from fastapi import HTTPException, UploadFile, File
from activity404 import ActivityGate, ExclusiveMiddleware
from backup403 import snapshot
import logging
import timeframe

LIMIT=200*1024*1024

# Tables created lazily by existing application modules; no data is discarded.
OPTIONAL_DDL = ['CREATE TABLE IF NOT EXISTS class_limits (project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE, class_id INTEGER REFERENCES classes(id) ON DELETE CASCADE, config TEXT NOT NULL, PRIMARY KEY(project_id,class_id))', 'CREATE TABLE IF NOT EXISTS subject_limits (project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE, subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE, config TEXT NOT NULL, PRIMARY KEY(project_id,subject_id))', 'CREATE TABLE IF NOT EXISTS teacher_limits (project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE, teacher_id INTEGER REFERENCES teachers(id) ON DELETE CASCADE, config TEXT NOT NULL, PRIMARY KEY(project_id,teacher_id))', 'CREATE TABLE IF NOT EXISTS rule_templates (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL, config TEXT NOT NULL, UNIQUE(kind,name))', 'CREATE TABLE IF NOT EXISTS optimization_profiles (project_id INTEGER PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE, config TEXT NOT NULL)', 'CREATE TABLE IF NOT EXISTS reserve_rules (project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE, subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE, config TEXT NOT NULL, PRIMARY KEY(project_id,subject_id))', 'CREATE TABLE IF NOT EXISTS solver_runs (id TEXT PRIMARY KEY, project_id INTEGER, created TEXT, result TEXT)', 'CREATE TABLE IF NOT EXISTS data93_settings(key TEXT PRIMARY KEY,value TEXT NOT NULL)', 'CREATE TABLE IF NOT EXISTS data93_log(id INTEGER PRIMARY KEY,action TEXT,name TEXT,created TEXT)']

OPTIONAL_DDL.append("CREATE TABLE IF NOT EXISTS afternoon_groups(id INTEGER PRIMARY KEY, term_id INTEGER NOT NULL REFERENCES terms(id), subject_id INTEGER NOT NULL REFERENCES subjects(id), teacher_id INTEGER NOT NULL REFERENCES teachers(id), room_id INTEGER REFERENCES rooms(id), name TEXT NOT NULL, activity TEXT NOT NULL, blocks INTEGER NOT NULL CHECK(blocks>0), members TEXT NOT NULL)")

def complete(c):
    for ddl in OPTIONAL_DDL: c.execute(ddl)
    c.commit()

def canonical_sql(sql):
    # Ignore formatting and column/constraint declaration order only for CREATE TABLE.
    # Preserve quoted literals, collations, checks, defaults and constraint definitions.
    tokens=re.findall(r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|`[^`]*`|\[[^\]]*\]|[\w]+|[^\s]",sql or '')
    tokens=[t if t.startswith(("'",'"','`','[')) else t.lower() for t in tokens]
    if tokens[:2]==['create','table'] and '(' in tokens:
        i=tokens.index('('); depth=0; parts=[]; part=[]
        for j in range(i+1,len(tokens)):
            t=tokens[j]
            if t==')' and depth==0:
                parts.append(tuple(part)); return (tuple(tokens[:i]),tuple(sorted(parts)),tuple(tokens[j+1:]))
            if t==',' and depth==0: parts.append(tuple(part));part=[];continue
            if t=='(': depth+=1
            if t==')': depth-=1
            part.append(t)
    return tuple(tokens)

def signature(c):
    return {(r[0],r[1]):canonical_sql(r[2]) for r in c.execute("SELECT type,name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")}

def check_integrity(c):
    if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('CSDL không toàn vẹn')
    if c.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('CSDL có lỗi liên kết dữ liệu')

def normalized(path, live, target):
    # Work on private copies, never migrate an uploaded file or live DB during validation.
    with connection(Path(path).resolve().as_uri()+'?mode=ro',uri=True) as src, connection(target) as c, connection(Path(live).resolve().as_uri()+'?mode=ro',uri=True) as current, connection(':memory:') as ref:
        src.execute('PRAGMA trusted_schema=OFF'); check_version(src); check_integrity(src)
        src.backup(c); current.backup(ref)
        c.execute('PRAGMA trusted_schema=OFF'); ref.execute('PRAGMA trusted_schema=OFF')
        complete(c); complete(ref)
        a,b=signature(c),signature(ref)
        missing=b.keys()-a.keys(); extra=a.keys()-b.keys(); changed={k for k in a.keys()&b.keys() if a[k]!=b[k]}
        if missing or extra or changed:
            fmt=lambda keys: ', '.join(k[1] for k in sorted(keys)) or 'không'
            raise ValueError('Cấu trúc CSDL không tương thích. Thiếu: '+fmt(missing)+'; dư: '+fmt(extra)+'; khác định nghĩa: '+fmt(changed))
        check_integrity(c)
        return {t:c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('teachers','classes','plans','assignments','projects')}

def validate(path, live):
    try:
        with tempfile.TemporaryDirectory() as d:
            return normalized(path,live,Path(d)/'checked.sqlite3')
    except (sqlite3.Error,ValueError) as e: raise HTTPException(422,'Không thể sử dụng bản sao: '+str(e))

def restore(m,path):
    try:
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'checked.sqlite3'
            counts=normalized(path,m.DB,target)
            saved=timeframe.backup(m,kind='before_restore')
            # Atomic publication only after verification; never replace a live journal.
            if any(Path(str(m.DB)+suffix).exists() for suffix in ('-wal','-shm','-journal')):
                raise ValueError('CSDL còn tệp nhật ký. Hãy dừng phần mềm và kiểm tra.')
            snapshot(target,m.DB,replace=True)
            audit(m,'Phục hồi thành công',Path(path).name)
            return {'counts':counts,'safety_backup':os.path.basename(saved)}
    except (sqlite3.Error,ValueError,OSError) as e:
        audit(m,'Phục hồi thất bại',Path(path).name)
        raise HTTPException(422,'Không thể phục hồi bản sao: '+str(e)) from e


def audit(m, action, name):
    # Audit failure must not turn a committed restore into a reported failure.
    try:
        with m.db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS data93_log(id INTEGER PRIMARY KEY,action TEXT,name TEXT,created TEXT)')
            c.execute('INSERT INTO data93_log(action,name,created) VALUES(?,?,?)',
                      (action,name,datetime.now().isoformat(timespec='seconds')))
    except Exception:
        logging.getLogger(__name__).exception('Không thể ghi nhật ký phục hồi')


def install(m):
    with m.db() as c: complete(c)
    m.activity_gate = ActivityGate()
    m.app.add_middleware(ExclusiveMiddleware,gate=m.activity_gate)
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
