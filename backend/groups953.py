import json
from fastapi import HTTPException

def init(c):
    c.execute('''CREATE TABLE IF NOT EXISTS afternoon_groups(id INTEGER PRIMARY KEY, term_id INTEGER NOT NULL REFERENCES terms(id), subject_id INTEGER NOT NULL REFERENCES subjects(id), teacher_id INTEGER NOT NULL REFERENCES teachers(id), room_id INTEGER REFERENCES rooms(id), name TEXT NOT NULL, activity TEXT NOT NULL, blocks INTEGER NOT NULL CHECK(blocks>0), members TEXT NOT NULL)''')

def rows(c,term):
    return [dict(r, members=json.loads(r['members'])) for r in c.execute('SELECT * FROM afternoon_groups WHERE term_id=? ORDER BY id',(term,))]

def validate(c,g,skip=0):
    errors=[]
    def lookup(table,i): return c.execute(f'SELECT * FROM {table} WHERE id=?',(i,)).fetchone()
    for table,key in [('terms','term_id'),('subjects','subject_id'),('teachers','teacher_id')]:
        if not lookup(table,g[key]): errors.append('Không tìm thấy '+{'terms':'học kỳ','subjects':'môn','teachers':'giáo viên'}[table])
    if g['activity'] not in ('Học ôn','Chính khóa'): errors.append('Loại hình không hợp lệ')
    if not g['name'].strip() or not 1<=g['blocks']<=7 or len(set(g['members']))<2: errors.append('Cần tên nhóm, ít nhất hai lớp và 1–7 buổi')
    size=0
    for cl in g['members']:
        r=lookup('classes',cl)
        if not r: errors.append(f'Không tìm thấy lớp ID {cl}'); continue
        size+=r['size'] or 0
        if r['session'] not in ('Chiều','Cả hai'): errors.append(f"{r['name']}: chưa học chiều")
        p=c.execute("SELECT * FROM plans WHERE term_id=? AND class_id=? AND subject_id=? AND activity=? AND session='Chiều'",(g['term_id'],cl,g['subject_id'],g['activity'])).fetchone()
        if not p: errors.append(f"{r['name']}: chưa có kế hoạch chiều"); continue
        a=c.execute('SELECT * FROM assignments WHERE plan_id=? AND teacher_id=?',(p['id'],g['teacher_id'])).fetchone()
        used=sum(x['blocks'] for x in rows(c,g['term_id']) if x['id']!=skip and x['subject_id']==g['subject_id'] and x['activity']==g['activity'] and cl in x['members'])
        teacher_used=sum(x['blocks'] for x in rows(c,g['term_id']) if x['id']!=skip and x['subject_id']==g['subject_id'] and x['activity']==g['activity'] and x['teacher_id']==g['teacher_id'] and cl in x['members'])
        if p['periods']<used+g['blocks']: errors.append(f"{r['name']}: không đủ số buổi kế hoạch")
        if not a or (p['periods'] if c.execute('SELECT COUNT(*) FROM assignments WHERE plan_id=?',(p['id'],)).fetchone()[0]==1 else a['periods'])<teacher_used+g['blocks']: errors.append(f"{r['name']}: chưa đủ phân công cho GV đã chọn")
        if a and a['room_id'] and a['room_id']!=g['room_id']: errors.append(f"{r['name']}: phòng phân công khác phòng nhóm")
    if g['room_id']:
        room=lookup('rooms',g['room_id'])
        if not room: errors.append('Không tìm thấy phòng')
        elif room['capacity'] and room['capacity']<size: errors.append(f'Phòng không đủ sức chứa ({size} học sinh)')
    return errors

def install(m):
    with m.db() as c: init(c)
    @m.app.get('/api/afternoon-groups/list/{term}')
    def get(term:int):
        with m.db() as c: return [dict(g,errors=validate(c,g,g['id'])) for g in rows(c,term)]
    @m.app.post('/api/afternoon-groups/item/save')
    def save(data:dict):
        try:
            i=int(data.get('id') or 0); g={k:int(data[k]) for k in ('term_id','subject_id','teacher_id','blocks')}; g.update(name=str(data['name']).strip(),activity=str(data['activity']),room_id=int(data['room_id']) if data.get('room_id') else None,members=sorted(set(map(int,data['members']))))
        except (KeyError,ValueError,TypeError): raise HTTPException(422,'Dữ liệu nhóm không hợp lệ')
        with m.db() as c:
            c.execute('BEGIN IMMEDIATE'); errors=validate(c,g,i)
            if errors: raise HTTPException(422,'; '.join(errors))
            keys=list(g); vals=[json.dumps(g[k]) if k=='members' else g[k] for k in keys]
            if i:
                if not c.execute('UPDATE afternoon_groups SET '+','.join(k+'=?' for k in keys)+' WHERE id=?',vals+[i]).rowcount: raise HTTPException(404,'Không tìm thấy nhóm')
            else: i=c.execute('INSERT INTO afternoon_groups('+','.join(keys)+') VALUES('+','.join('?' for k in keys)+')',vals).lastrowid
            return {'id':i}
    @m.app.delete('/api/afternoon-groups/item/{i}')
    def delete(i:int):
        with m.db() as c: c.execute('DELETE FROM afternoon_groups WHERE id=?',(i,)); return {'count':1}
