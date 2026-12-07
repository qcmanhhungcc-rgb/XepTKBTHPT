"""Offline Fix 3: find a sufficient relaxation, then minimize it by deletion."""
import argparse
import json
import sqlite3
from pathlib import Path
from diagnose_multiclass import snapshot

FEASIBLE = {'FEASIBLE', 'OPTIMAL'}
TABLES = ('teacher_rules', 'class_rules', 'fixed_lessons')


def diagnose(source, pid, classes, slot, seconds, workers, budget=120, solve_fn=None):
    if solve_fn is None:
        from solver60 import solve as solve_fn
    names = dict(source.execute('SELECT name,id FROM classes'))
    ids = [names[n] for n in classes]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError('Invalid class selection')
    marks = ','.join('?' for _ in ids)
    project = source.execute('SELECT term_id FROM projects WHERE id=?',(pid,)).fetchone()
    if not project:
        raise ValueError('Unknown project')
    term = project[0]
    if not source.execute("SELECT 1 FROM slots WHERE id=? AND term_id=? AND session='Sáng'",(slot,term)).fetchone():
        raise ValueError('Invalid morning slot')
    groups = {}
    queries = {
        'teacher_rules': f"SELECT r.*,t.name teacher,s.name position FROM teacher_rules r JOIN teachers t ON t.id=r.target_id JOIN slots s ON s.id=r.slot_id WHERE r.project_id=? AND r.kind='Cấm tiết' AND s.term_id=? AND s.session='Sáng' AND r.target_id IN (SELECT a.teacher_id FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE p.term_id=? AND p.session='Sáng' AND p.periods>0 AND p.class_id IN ({marks})) ORDER BY r.target_id,r.id",
        'class_rules': f"SELECT r.*,cl.name class_name,s.name position FROM class_rules r JOIN classes cl ON cl.id=r.target_id JOIN slots s ON s.id=r.slot_id WHERE r.project_id=? AND r.kind='Cấm tiết' AND s.term_id=? AND r.slot_id=? AND r.target_id IN ({marks}) ORDER BY r.id",
        'fixed_lessons': f"SELECT r.*,t.name teacher,cl.name class_name,sub.name subject,s.name position FROM fixed_lessons r JOIN assignments a ON a.id=r.assignment_id JOIN plans p ON p.id=a.plan_id JOIN teachers t ON t.id=a.teacher_id JOIN classes cl ON cl.id=p.class_id JOIN subjects sub ON sub.id=p.subject_id JOIN slots s ON s.id=r.slot_id WHERE r.project_id=? AND s.term_id=? AND s.session='Sáng' AND p.class_id IN ({marks}) ORDER BY r.id"
    }
    records = {}
    for table in TABLES:
        args = (pid,term,term,*ids) if table=='teacher_rules' else (pid,term,slot,*ids) if table=='class_rules' else (pid,term,*ids)
        groups[table] = []
        for row in source.execute(queries[table],args):
            key=(table,row['id']); records[key]=dict(row); groups[table].append(key)
    report={'project':pid,'classes':classes,'slot':slot,'tests':[],'relaxations':{},'source_unchanged':True,'budget':budget}
    def run(label, removed):
        if len(report['tests'])>=budget: return 'BUDGET'
        c=sqlite3.connect(':memory:'); c.row_factory=sqlite3.Row
        try:
            source.backup(c)
            for table in TABLES:
                c.executemany('DELETE FROM '+table+' WHERE project_id=? AND id=?',[(pid,i) for t,i in removed if t==table])
            c.commit()
            try:
                r=solve_fn(c,pid,seconds,class_ids=ids,workers=workers,session_scope='morning')
                status=r['status']; detail=None
            except Exception as e:
                status='ERROR'; detail=str(getattr(e,'detail',e))
            report['tests'].append({'test':label,'status':status,'removed':[list(k) for k in removed],'detail':detail})
            print(len(report['tests']),label,status,flush=True)
            return status
        finally: c.close()
    if run('E01 baseline',[])!='INFEASIBLE': return report
    for table,keys in groups.items():
        if not keys or run(table+' all',keys) not in FEASIBLE: continue
        # Restore chunks, then individual rows. Only accept proven feasible trials.
        current=keys[:]; uncertain=False; granularity=2
        while len(current)>1 and len(report['tests'])<budget:
            size=(len(current)+granularity-1)//granularity
            changed=False
            for start in range(0,len(current),size):
                trial=current[:start]+current[start+size:]
                status=run(table+' restore chunk',trial)
                if status in FEASIBLE: current=trial; changed=True; break
                if status not in ('INFEASIBLE',): uncertain=True
                if status=='BUDGET': break
            if changed: granularity=max(2,granularity-1)
            elif size==1: break
            else: granularity=min(len(current),granularity*2)
        checks=[]
        for key in current:
            checks.append(run(table+' verify '+str(key[1]),[k for k in current if k!=key]))
        report['relaxations'][table]={'removed':[records[k] for k in current], 'feasible_proven':True,'minimal_proven':bool(current) and all(s=='INFEASIBLE' for s in checks),'verification':checks}
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('database',type=Path); p.add_argument('--project',type=int,default=1)
    p.add_argument('--classes',nargs='+',default=['10A3','10C1','10C2','10D1','10D2','10D3','10D4'])
    p.add_argument('--slot',type=int,default=45); p.add_argument('--seconds',type=int,default=15)
    p.add_argument('--workers',type=int,default=8); p.add_argument('--budget',type=int,default=120)
    p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    if not 1<=a.seconds<=300 or not 1<=a.workers<=64 or a.budget<1 or a.output.exists(): p.error('Invalid limits or existing output')
    c=snapshot(a.database)
    try: report=diagnose(c,a.project,a.classes,a.slot,a.seconds,a.workers,a.budget)
    finally: c.close()
    with a.output.open('x',encoding='utf-8') as f: json.dump(report,f,ensure_ascii=False,indent=2)

if __name__=='__main__': main()
