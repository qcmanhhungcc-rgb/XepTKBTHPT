"""Read-only counterfactual analysis for fresh scheduling scopes.
All trials use independent in-memory copies; no result is published.
"""
import sqlite3
import time

FEASIBLE = {'FEASIBLE', 'OPTIMAL'}
TABLES = {'teacher_rules': 'teacher_id', 'class_rules': 'class_id',
          'subject_rules': 'subject_id', 'room_rules': 'room_id'}


def analyze(source, pid, class_ids=None, session_scope='morning', seconds=15,
            workers=4, budget=120, stop=None, progress=None, solve_fn=None):
    if session_scope not in ('morning', 'afternoon', 'both'):
        raise ValueError('Phạm vi buổi không hợp lệ')
    if not 1 <= seconds <= 300 or not 1 <= workers <= 64 or not 1 <= budget <= 1000:
        raise ValueError('Giới hạn chẩn đoán không hợp lệ')
    if solve_fn is None:
        from solver60 import solve as real_solve
        def solve_fn(*args, **kwargs):
            return real_solve(*args, **kwargs, job={"stop": stop} if stop is not None else None, feasibility_only=True)
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    try:
        source.backup(db)
        return _analyze(db, pid, class_ids, session_scope, seconds, workers,
                        budget, stop, progress, solve_fn)
    finally:
        db.close()


def _analyze(db, pid, class_ids, scope, seconds, workers, budget, stop, progress, solve):
    project = db.execute('SELECT term_id FROM projects WHERE id=?', (pid,)).fetchone()
    if not project:
        raise ValueError('Không tìm thấy phương án')
    term = project[0]
    sessions = {'morning': ('Sáng', 'Cả hai'), 'afternoon': ('Chiều', 'Cả hai'),
                'both': ('Sáng', 'Chiều', 'Cả hai')}[scope]
    plans = [dict(r) for r in db.execute('SELECT * FROM plans WHERE term_id=? AND periods>0', (term,)) if r['session'] in sessions]
    available = {p['class_id'] for p in plans}
    ids = sorted(available if class_ids is None else set(class_ids))
    if not ids or not set(ids) <= available:
        raise ValueError('Phạm vi lớp không có kế hoạch hợp lệ')
    names = dict(db.execute('SELECT id,name FROM classes'))
    report = dict(project=pid, session_scope=scope, class_ids=ids, classes=[names[i] for i in ids],
                  tests=[], alternatives=[], subset_minimal_proven=False, budget=budget,
                  baseline=None, state='complete', schema_version=1)
    started = time.monotonic()

    def run(label, selected, removed=()):
        if stop is not None and stop.is_set():
            report['state'] = 'cancelled'; return 'CANCELLED'
        if len(report['tests']) >= budget:
            report['state'] = 'budget'; return 'BUDGET'
        c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
        try:
            db.backup(c)
            for table, rid in removed:
                if table not in (*TABLES, 'fixed_lessons'):
                    raise ValueError('Invalid table')
                c.execute('DELETE FROM '+table+' WHERE project_id=? AND id=?', (pid,rid))
            c.commit()
            try:
                r = solve(c,pid,seconds,class_ids=None if class_ids is None else selected,workers=workers,session_scope=scope)
                status = r['status']; detail = None
                expected = sum(p['periods'] * (3 if p['session']=='Chiều' else 1) for p in plans if p['class_id'] in selected)
                actual = len(r.get('rows', []))
                if status in FEASIBLE and actual != expected:
                    status='ERROR'; detail='Số tiết kết quả không khớp kế hoạch'
            except Exception as e:
                status='ERROR'; detail=str(getattr(e,'detail',e)); actual=None
            item=dict(test=label,status=status,class_ids=list(selected),removed=[list(k) for k in removed],periods=actual,detail=detail)
            report['tests'].append(item)
            if progress: progress(dict(item, completed=len(report['tests']), budget=budget))
            return status
        finally:
            c.close()

    def finish():
        if stop is not None and stop.is_set(): report['state']='cancelled'
        report['elapsed_seconds']=time.monotonic()-started
        return report

    report['baseline']=run('baseline',ids)
    if report['baseline']!='INFEASIBLE': return finish()
    core=ids[:]
    # Recheck the final subset, not merely the earlier larger subsets.
    for i in (ids if class_ids is not None else []):
        trial=[j for j in core if j!=i]
        if trial and run('subset',trial)=='INFEASIBLE': core=trial
        if report['state']!='complete': break
    report['subset_ids']=core; report['subset_classes']=[names[i] for i in core]
    checks=[run('subset_verify',[j for j in core if j!=i]) for i in core if len(core)>1 and class_ids is not None]
    report['subset_minimal_proven']=class_ids is not None and all(s in FEASIBLE for s in checks)
    if report['state']!='complete': return finish()
    slots={r['id']:dict(r) for r in db.execute('SELECT * FROM slots WHERE term_id=?',(term,)) if r['session'] in sessions and r['activity']!='Không sử dụng'}
    pmap={p['id']:p for p in plans if p['class_id'] in core}
    assignments={r['id']:dict(r) for r in db.execute('SELECT * FROM assignments') if r['plan_id'] in pmap }
    targets={'class_id':set(core),'subject_id':{p['subject_id'] for p in pmap.values()},
             'teacher_id':{a['teacher_id'] for a in assignments.values()},'room_id':{a['room_id'] for a in assignments.values()}}
    catalogs={k:dict(db.execute('SELECT id,name FROM '+t)) for k,t in [('teacher_id','teachers'),('class_id','classes'),('subject_id','subjects'),('room_id','rooms')]}
    groups={}
    for table,key in TABLES.items():
        groups[table]=[dict(r,table=table,entity=catalogs[key].get(r['target_id']),position=slots[r['slot_id']]['name']) for r in db.execute('SELECT * FROM '+table+" WHERE project_id=? AND kind='Cấm tiết' ORDER BY id",(pid,)) if r['target_id'] in targets[key] and r['slot_id'] in slots]
    groups['fixed_lessons']=[]
    for r in db.execute('SELECT * FROM fixed_lessons WHERE project_id=? ORDER BY id',(pid,)):
        if r['assignment_id'] not in assignments or r['slot_id'] not in slots: continue
        a=assignments[r['assignment_id']]; p=pmap[a['plan_id']]
        groups['fixed_lessons'].append(dict(r,table='fixed_lessons',teacher=catalogs['teacher_id'].get(a['teacher_id']),class_name=names[p['class_id']],subject=catalogs['subject_id'].get(p['subject_id']),position=slots[r['slot_id']]['name']))
    for table,records in groups.items():
        if report['state']!='complete': break
        keys=[(table,r['id']) for r in records]
        if not keys or run(table+'_all',core,keys) not in FEASIBLE: continue
        current=keys[:]; granularity=2
        while len(current)>1 and report['state']=='complete':
            size=(len(current)+granularity-1)//granularity
            changed=False
            for start in range(0,len(current),size):
                trial=current[:start]+current[start+size:]
                if run(table+'_restore',core,trial) in FEASIBLE:
                    current=trial; changed=True; break
                if report['state']!='complete': break
            if changed: granularity=max(2,granularity-1)
            elif size==1: break
            else: granularity=min(len(current),granularity*2)
        verification=[run(table+'_verify',core,[k for k in current if k!=key]) for key in current]
        full=run(table+'_full_scope',ids,current)
        report['alternatives'].append(dict(category=table,removed=[r for r in records if (table,r['id']) in current],subset_feasible=True,minimal_proven=all(s=='INFEASIBLE' for s in verification),verification=verification,full_scope_status=full,full_scope_feasible=full in FEASIBLE))
    return finish()
