"""Explicit offline schema baseline migration; no business data rewrites."""
import json
from pathlib import Path
from datetime import datetime
from database import connection
from data_offline import copy
from .schema_v1 import REQUIRED

VERSION = 1


def check_version(c):
    version = c.execute('PRAGMA user_version').fetchone()[0]
    if version not in (0, VERSION):
        raise ValueError(f'Phiên bản CSDL {version} chưa được hỗ trợ.')
    return version


def audit(c):
    version = check_version(c)
    errors, warnings = [], []
    for row in c.execute('PRAGMA integrity_check'):
        if row[0] != 'ok': errors.append('SQLite: '+row[0])
    for row in c.execute('PRAGMA foreign_key_check'):
        errors.append(f'Khóa ngoại: {tuple(row)}')
    for table, columns in REQUIRED.items():
        actual = {r[1] for r in c.execute(f'PRAGMA table_info("{table}")')}
        missing = set(columns)-actual
        if missing: errors.append(f'{table}: thiếu cột '+', '.join(sorted(missing)))
    if errors: return dict(version=version, errors=errors, warnings=warnings)
    ids = {t:{r[0] for r in c.execute(f'SELECT id FROM {t}')} for t in ('projects','classes','teachers','subjects','rooms','assignments','slots')}
    for rid,pid,raw in c.execute('SELECT id,project_id,result FROM solver_runs'):
        if pid not in ids['projects']: warnings.append(f'TKB {rid}: thiếu phương án {pid}')
        try:
            result=json.loads(raw)
            rows=result['rows']
            if not isinstance(rows,list): raise ValueError()
            for i,row in enumerate(rows):
                if not isinstance(row,dict): raise ValueError()
                for key,table in [('assignment_id','assignments'),('slot_id','slots'),('class_id','classes'),('teacher_id','teachers'),('subject_id','subjects'),('room_id','rooms')]:
                    value=row.get(key)
                    if key=='room_id' and value is None: continue
                    if type(value) is not int or value not in ids[table]: warnings.append(f'TKB {rid}, dòng {i+1}: {key} không hợp lệ')
        except (ValueError,TypeError,KeyError): warnings.append(f'TKB {rid}: JSON kết quả không hợp lệ')
    for gid,raw in c.execute('SELECT id,members FROM afternoon_groups'):
        try:
            members=json.loads(raw)
            if not isinstance(members,list) or any(type(x) is not int for x in members): raise ValueError()
            if len(set(members))<2 or len(set(members))!=len(members) or not set(members)<=ids['classes']: raise ValueError()
        except (ValueError,TypeError): warnings.append(f'Nhóm ghép {gid}: danh sách lớp không hợp lệ')
    return dict(version=version, errors=errors, warnings=warnings)


def migrate(path):
    path=Path(path).resolve(strict=True)
    with connection(path.as_uri()+'?mode=ro',uri=True) as c:
        report=audit(c)
    if report['errors']: raise ValueError('CSDL không đạt kiểm tra: '+ '; '.join(report['errors']))
    if report['version']==VERSION: return dict(report, changed=False)
    saved=path.parent/'backups'/('before_schema_v1_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.sqlite3')
    copy(path,saved)
    with connection(path,foreign_keys=True) as c:
        c.execute('BEGIN IMMEDIATE')
        report=audit(c)
        if report['errors'] or report['version']!=0: raise ValueError('CSDL đã thay đổi hoặc không hợp lệ; dừng migration.')
        c.execute('PRAGMA user_version=1')
        c.commit()
    return dict(report,version=VERSION,changed=True,backup=str(saved))
