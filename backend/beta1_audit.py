"""Read-only operational audit of a selected THPT timetable project."""
import argparse
import json
from pathlib import Path
from database import connection


def audit(c, project_id):
    project = c.execute('SELECT term_id FROM projects WHERE id=?', (project_id,)).fetchone()
    if project is None:
        raise ValueError('Không tìm thấy phương án TKB')
    term = project[0]
    issues = []
    def issue(code, severity, **details):
        issues.append(dict(code=code, severity=severity, **details))
    counts = {t: c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('teachers','classes','subjects')}
    plans = list(c.execute('SELECT p.*, count(a.id) AS assigned_teachers, coalesce(sum(a.periods),0) AS assigned_units FROM plans p LEFT JOIN assignments a ON a.plan_id=p.id WHERE p.term_id=? GROUP BY p.id ORDER BY p.id', (term,)))
    counts['plans'] = len(plans)
    counts['assignments'] = sum(p['assigned_teachers'] for p in plans)
    counts['class_activities'] = c.execute('SELECT count(*) FROM class_activities WHERE project_id=?',(project_id,)).fetchone()[0]
    if not plans:
        issue('no_plans','error')
    for p in plans:
        n, units = p['assigned_teachers'], p['periods']
        # A single teacher inherits the current plan, per afternoon955.effective.
        effective = units if n == 1 and units > 0 else (p['assigned_units'] if units > 0 else 0)
        if units < 0:
            issue('negative_plan','error',plan_id=p['id'])
        elif effective != units:
            issue('assignment_mismatch','error',plan_id=p['id'],planned=units,assigned=effective)
        if n == 1 and units > 0 and p['assigned_units'] != units:
            issue('stored_assignment_differs','warning',plan_id=p['id'],planned=units,stored=p['assigned_units'])
    for r in c.execute('SELECT ca.id, s.term_id, s.activity FROM class_activities ca JOIN slots s ON s.id=ca.slot_id WHERE ca.project_id=? ORDER BY ca.id',(project_id,)):
        if r['term_id'] != term or r['activity']=='Không sử dụng':
            issue('activity_invalid_slot','error',activity_id=r['id'])
    for r in c.execute('SELECT f.id, ca.id AS activity_id FROM fixed_lessons f JOIN assignments a ON a.id=f.assignment_id JOIN plans p ON p.id=a.plan_id JOIN class_activities ca ON ca.project_id=f.project_id AND ca.class_id=p.class_id AND ca.slot_id=f.slot_id WHERE f.project_id=? ORDER BY f.id',(project_id,)):
        issue('fixed_activity_conflict','error',fixed_id=r['id'],activity_id=r['activity_id'])
    integrity = [r[0] for r in c.execute('PRAGMA quick_check')]
    if integrity != ['ok']:
        issue('database_integrity','error')
    fk = list(c.execute('PRAGMA foreign_key_check'))
    if fk:
        issue('foreign_key_violation','error',count=len(fk))
    return dict(project_id=project_id,term_id=term,counts=counts,issues=issues,errors=sum(i['severity']=='error' for i in issues),warnings=sum(i['severity']=='warning' for i in issues))


def read_report(path, project_id=None):
    path = Path(path).expanduser().resolve(strict=True)
    with connection(path.as_uri()+'?mode=ro',uri=True,rows=True) as c:
        c.execute('PRAGMA query_only=ON')
        c.execute('BEGIN')
        if project_id is None:
            return {'projects':[dict(r) for r in c.execute('SELECT id,term_id FROM projects ORDER BY id')]}
        return audit(c,project_id)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database')
    parser.add_argument('--project',type=int)
    args=parser.parse_args()
    report=read_report(args.database,args.project)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 2 if report.get('errors') else 0


if __name__=='__main__':
    raise SystemExit(main())
