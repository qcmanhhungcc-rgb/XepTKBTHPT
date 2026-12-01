import datetime, json, uuid
from fastapi import HTTPException
from manual70 import validate
from result_guard943 import validate as guard
from optimization import load

def merge(c,pid,data,save=False):
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone(): raise HTTPException(404,'Chưa có lịch sử')
    term=c.execute('SELECT term_id FROM projects WHERE id=?',(pid,)).fetchone()
    if not term: raise HTTPException(404,'Không tìm thấy phương án')
    slots={r['id']:r['session'] for r in c.execute('SELECT * FROM slots WHERE term_id=?',(term[0],))}
    rows=[]; locks=[]; sources=[]; counts=[]
    for scope,session in [('morning','Sáng'),('afternoon','Chiều')]:
        rid=data.get(scope)
        r=c.execute('SELECT result FROM solver_runs WHERE id=? AND project_id=?',(rid,pid)).fetchone()
        if not r: raise HTTPException(404,'Không tìm thấy TKB '+session)
        d=json.loads(r[0]); rr=d.get('rows',[])
        if d.get('class_ids') is not None or d.get('session_scope')!=scope or d.get('status') not in ('OPTIMAL','FEASIBLE','MANUAL') or not rr or d.get('afternoon_unit')!='block3': raise HTTPException(422,'Chọn TKB toàn trường đúng buổi, phiên bản hỗ trợ cụm chiều: '+session)
        if any(slots.get(x['slot_id'])!=session for x in rr): raise HTTPException(422,'Vị trí không đúng buổi: '+session)
        keys={(x['assignment_id'],x['slot_id']) for x in rr}
        locks.extend(list(k) for k in map(tuple,d.get('manual_locks',[])) if k in keys)
        # Unit numbers are local to each solve; namespace by assigning fresh integers.
        units={}
        for x in rr:
            u=x.get('unit',x['assignment_id'])
            if u not in units: units[u]=len(rows)
            rows.append(dict(x,unit=units[u]))
        sources.append(rid); counts.append(len(rr))
    result=dict(status='FEASIBLE',seconds=0.0,rows=rows,class_ids=None,session_scope='both',afternoon_unit='block3',manual_locks=locks,merged_from=sources,optimization_profile=load(c,pid),warnings=[])
    guard(c,pid,result)
    q=validate(c,pid,result)
    soft=[x for x in q['advanced']['details'] if x['mode']!='hard']
    if save:
        if soft and not data.get('accept_soft'): raise HTTPException(422,'Cần xác nhận các ràng buộc ưu tiên chưa đạt')
        result.update(run_id=uuid.uuid4().hex,name=str(data.get('name') or 'TKB ghép sáng – chiều').strip()[:150])
        c.execute('INSERT INTO solver_runs VALUES (?,?,?,?)',(result['run_id'],pid,datetime.datetime.now().isoformat(),json.dumps(result,ensure_ascii=False)))
        return result
    return dict(morning=counts[0],afternoon=counts[1],total=len(rows),soft=soft)

def install(m):
    @m.app.post('/api/solver/merge/{pid}')
    def endpoint(pid:int,data:dict):
        with m.db() as c:
            c.execute('BEGIN IMMEDIATE')
            return merge(c,pid,data,data.get('save') is True)
