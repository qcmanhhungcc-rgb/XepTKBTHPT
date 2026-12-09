"""Read-only V2 repository and verified copy-only recovery to V1."""
import os
import sqlite3
import tempfile
from pathlib import Path
from contextlib import closing

TABLES = ('flexible_metadata','flexible_plans','flexible_assignments','flexible_units','flexible_unit_members')

def connect(path):
    return sqlite3.connect(Path(path).resolve(strict=True).as_uri()+'?mode=ro', uri=True)

def validate(c):
    if c.execute('PRAGMA user_version').fetchone()[0] != 2:
        raise ValueError('Expected schema V2')
    if c.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or c.execute('PRAGMA foreign_key_check').fetchone():
        raise ValueError('Database integrity failed')
    if dict(c.execute('SELECT key,value FROM flexible_metadata')).get('quantity_encoding') != 'actual_periods_v2':
        raise ValueError('Unknown quantity encoding')
    for table,key in [('plans','plan_id'),('assignments','assignment_id')]:
        if c.execute(f'SELECT id FROM {table} EXCEPT SELECT {key} FROM flexible_{table}').fetchone():
            raise ValueError('Missing projection: '+table)
    if c.execute('''SELECT a.assignment_id FROM flexible_assignments a LEFT JOIN flexible_unit_members m ON m.assignment_id=a.assignment_id LEFT JOIN flexible_units u ON u.id=m.unit_id GROUP BY a.assignment_id HAVING a.actual_periods != COALESCE(SUM(u.actual_periods),0)''').fetchone():
        raise ValueError('Assignment conservation failed')
    if c.execute('''SELECT u.id FROM flexible_units u LEFT JOIN flexible_unit_members m ON m.unit_id=u.id LEFT JOIN assignments a ON a.id=m.assignment_id LEFT JOIN plans p ON p.id=a.plan_id GROUP BY u.id HAVING COUNT(m.assignment_id)=0 OR COUNT(DISTINCT p.class_id)!=COUNT(m.assignment_id) OR COUNT(DISTINCT a.teacher_id)!=1 OR COUNT(DISTINCT p.subject_id)!=1 OR SUM(CASE WHEN p.term_id=u.term_id AND p.activity=u.activity AND p.session=u.session THEN 0 ELSE 1 END)>0''').fetchone():
        raise ValueError('Invalid unit membership')
    if c.execute('''SELECT p.id FROM plans p JOIN flexible_plans f ON f.plan_id=p.id LEFT JOIN assignments a ON a.plan_id=p.id LEFT JOIN flexible_assignments fa ON fa.assignment_id=a.id GROUP BY p.id HAVING f.actual_periods != COALESCE(SUM(fa.actual_periods),0)''').fetchone():
        raise ValueError('Plan conservation failed')

def read_term(path, term_id):
    with closing(connect(path)) as c:
        c.execute('BEGIN')
        validate(c)
        return term_snapshot(c, term_id)

def term_snapshot(c, term_id):
    if not c.execute('SELECT id FROM terms WHERE id=?',(term_id,)).fetchone():
        raise ValueError('Unknown term')
    c.row_factory=sqlite3.Row
    def rows(sql): return [dict(r) for r in c.execute(sql,(term_id,))]
    plans=rows('SELECT f.*,p.term_id,p.class_id,p.subject_id,p.activity,p.session FROM flexible_plans f JOIN plans p ON p.id=f.plan_id WHERE p.term_id=? ORDER BY f.plan_id')
    assignments=rows('SELECT f.*,a.plan_id,a.teacher_id,a.room_id FROM flexible_assignments f JOIN assignments a ON a.id=f.assignment_id JOIN plans p ON p.id=a.plan_id WHERE p.term_id=? ORDER BY f.assignment_id')
    slots=rows('SELECT * FROM slots WHERE term_id=? ORDER BY id')
    units=rows('SELECT * FROM flexible_units WHERE term_id=? ORDER BY id')
    for u in units:
        u['assignment_ids']=[r[0] for r in c.execute('SELECT assignment_id FROM flexible_unit_members WHERE unit_id=? ORDER BY assignment_id',(u['id'],))]
    return dict(teachers=[dict(r) for r in c.execute("SELECT id,subject_id FROM teachers ORDER BY id")],term_id=term_id,plans=plans,assignments=assignments,units=units,slots=slots,totals=dict(plan_periods=sum(r['actual_periods'] for r in plans),assignment_periods=sum(r['actual_periods'] for r in assignments),teacher_periods=sum(r['actual_periods'] for r in units)))

def verify_legacy(v1,v2):
    with closing(connect(v1)) as a, closing(connect(v2)) as b:
        a.execute('BEGIN'); b.execute('BEGIN')
        if a.execute('PRAGMA user_version').fetchone()[0]!=1: raise ValueError('Expected schema V1')
        validate(b)
        def schema(c): return c.execute("SELECT type,name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name").fetchall()
        old=schema(a); new=[r for r in schema(b) if r[1] not in TABLES]
        if old!=new: raise ValueError('Legacy schema differs')
        for kind,name,_ in old:
            if kind!='table': continue
            q='"'+name.replace('"','""')+'"'
            from collections import Counter
            if Counter(a.execute('SELECT * FROM '+q))!=Counter(b.execute('SELECT * FROM '+q)):
                raise ValueError('Legacy rows differ: '+name)
        return True

def recover_copy(v1,v2,destination):
    """Recover original V1 snapshot, never reverse-convert changed V2 data."""
    dst=Path(destination).resolve()
    if dst.exists() or any(Path(str(dst)+s).exists() for s in ('-wal','-shm','-journal')): raise ValueError('Destination must be new')
    fd,name=tempfile.mkstemp(dir=dst.parent,prefix='.recover-',suffix='.sqlite3'); os.close(fd)
    try:
        with closing(connect(v1)) as a, closing(sqlite3.connect(name)) as b:
            a.backup(b)
            b.execute('PRAGMA journal_mode=DELETE')
            if b.execute('PRAGMA integrity_check').fetchall()!=[('ok',)] or b.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('Invalid recovery source')
        verify_legacy(name,v2)
        os.link(name,dst)
    finally:
        Path(name).unlink(missing_ok=True)

if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='cmd',required=True)
    r=sub.add_parser('read'); r.add_argument('v2'); r.add_argument('term',type=int)
    for cmd in ('verify','recover'):
        r=sub.add_parser(cmd); r.add_argument('v1'); r.add_argument('v2')
        if cmd=='recover': r.add_argument('destination')
    a=p.parse_args()
    if a.cmd=='read': print(json.dumps(read_term(a.v2,a.term)['totals'],ensure_ascii=False))
    elif a.cmd=='verify': print('PASS' if verify_legacy(a.v1,a.v2) else 'FAIL')
    else: recover_copy(a.v1,a.v2,a.destination); print('RECOVERY PASS')
