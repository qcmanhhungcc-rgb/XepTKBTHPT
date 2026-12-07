"""Offline counterfactual diagnostics. Never publish a timetable or write the source DB."""
import argparse
import json
import sqlite3
from pathlib import Path


def snapshot(path):
    path = Path(path).resolve(strict=True)
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    try:
        with sqlite3.connect(path.as_uri()+'?mode=ro', uri=True) as src:
            src.backup(c)
    except BaseException:
        c.close()
        raise
    return c


def diagnose(source, pid, grade, seconds, workers, probe_slot, solve_fn=None):
    if solve_fn is None:
        from solver60 import solve as solve_fn
    ids = [r['id'] for r in source.execute('SELECT id FROM classes WHERE grade=? ORDER BY id',(grade,))]
    if not ids:
        raise ValueError('Không có lớp trong khối')
    names = dict(source.execute('SELECT id,name FROM classes'))
    project = source.execute('SELECT term_id FROM projects WHERE id=?',(pid,)).fetchone()
    if not project:
        raise ValueError('Không có dự án')
    slot = source.execute('SELECT name FROM slots WHERE id=? AND term_id=? AND session=?',(probe_slot,project[0],'Sáng')).fetchone()
    if not slot:
        raise ValueError('Vị trí thử không thuộc buổi sáng của dự án')
    report = {'project':pid,'grade':grade,'slot':slot[0],'tests':[],'source_unchanged':True}
    def run(label, selected, table=None, where='', args=()):
        c = sqlite3.connect(':memory:'); c.row_factory=sqlite3.Row
        try:
            source.backup(c)
            removed=[]
            if table:
                removed=[dict(r) for r in c.execute('SELECT * FROM '+table+' WHERE '+where,args)]
                c.execute('DELETE FROM '+table+' WHERE '+where,args); c.commit()
            print(label, [names[i] for i in selected], flush=True)
            try:
                r=solve_fn(c,pid,seconds,class_ids=selected,workers=workers,session_scope='morning')
                item={'status':r['status'],'periods':len(r.get('rows',[])), 'performance':r.get('performance',{}),'diagnosis':r.get('diagnosis',{})}
            except Exception as e:
                item={'status':'ERROR','detail':str(getattr(e,'detail',e))}
            item.update(test=label,classes=[names[i] for i in selected],removed=removed)
            report['tests'].append(item)
            print('  '+item['status'],flush=True)
            return item['status']
        finally:
            c.close()
    if run('D01 baseline',ids)!='INFEASIBLE':
        return report
    marks=','.join('?' for _ in ids)
    run('D02 bỏ cấm tại vị trí thử',ids,'class_rules',f'project_id=? AND slot_id=? AND kind=? AND target_id IN ({marks})',(pid,probe_slot,'Cấm tiết',*ids))
    # Deletion-based class subset. UNKNOWN/ERROR never counts as proof.
    core=ids[:]; uncertain=False
    for i in ids:
        trial=[j for j in core if j!=i]
        if not trial: continue
        status=run('D03 bỏ lớp '+names[i],trial)
        if status=='INFEASIBLE': core=trial
        elif status not in ('FEASIBLE','OPTIMAL'): uncertain=True
    report['infeasible_subset']=[names[i] for i in core]
    report['subset_minimal_proven']=not uncertain
    # Probe one category at a time on the proven infeasible subset.
    for table,label in [('teacher_rules','D04 cấm giáo viên'),('subject_rules','D05 cấm môn'),('room_rules','D06 cấm phòng')]:
        run(label,core,table,'project_id=? AND kind=?',(pid,'Cấm tiết'))
    run('D07 tiết cố định',core,'fixed_lessons','project_id=?',(pid,))
    run('D08 tiết kép',core,'double_period_rules','project_id=?',(pid,))
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('database',type=Path); p.add_argument('--project',type=int,default=1)
    p.add_argument('--grade',type=int,default=10); p.add_argument('--seconds',type=int,default=15)
    p.add_argument('--workers',type=int,default=8); p.add_argument('--slot',type=int,default=45)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if not 1<=a.seconds<=300 or not 1<=a.workers<=64: p.error('Giới hạn thời gian/CPU không hợp lệ')
    if a.output.exists(): p.error('Tệp đầu ra đã tồn tại; chọn tên mới')
    c=snapshot(a.database)
    try: report=diagnose(c,a.project,a.grade,a.seconds,a.workers,a.slot)
    finally: c.close()
    with a.output.open('x',encoding='utf-8') as f: json.dump(report,f,ensure_ascii=False,indent=2)
    print('Báo cáo:',a.output)

if __name__=='__main__': main()
