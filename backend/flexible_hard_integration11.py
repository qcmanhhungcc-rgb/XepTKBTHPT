"""Step 3B: experimental full-term hard position enforcement, read-only."""
from collections import defaultdict
from contextlib import closing
import sqlite3
from flexible_repository11 import connect, validate, term_snapshot
from flexible_hard_constraints11 import inventory
from flexible_solver_adapter11 import adapt
from solver_integration11 import build_model


def compile_hard(data, rules):
    if not rules['inventory_valid'] or rules['term_id'] != data['term_id']:
        raise ValueError('Invalid constraint inventory or term mismatch')
    r = adapt(data, blocked=rules['blocked'], occupied=rules['occupied'])
    assignments = {a['assignment_id']: a for a in data['assignments']}
    plans = {p['plan_id']: p for p in data['plans']}
    targets = []
    for u in data['units']:
        t = set()
        for aid in u['assignment_ids']:
            a = assignments[aid]; p = plans[a['plan_id']]
            t.update((k,v) for k,v in [('assignment',aid),('class',p['class_id']),('subject',p['subject_id']),('teacher',a['teacher_id']),('room',a['room_id'])] if v is not None)
        targets.append(t)
    obligations = []
    for rule in rules['hard']:
        if rule['stage'] != '3B': continue
        if rule['source'] == 'fixed_lessons':
            o = rule['original']; key = ('assignment',o['assignment_id'],o['slot_id']); exact = True
        elif rule.get('rule') == 'Bắt buộc dạy':
            key = (rule['kind'],rule['target_id'],rule['slot_id']); exact = False
        elif rule['source'] == 'class_activities' or rule.get('rule') == 'Cấm tiết': continue
        else: raise ValueError('Unsupported Step 3B rule')
        obligations.append((key,exact,rule))
    wanted = {key for key,_,_ in obligations}
    index = defaultdict(list)
    for i,c in enumerate(r['candidates']):
        for k,t in targets[c.unit]:
            for slot in c.slots:
                key = (k,t,slot)
                if key in wanted: index[key].append(i)
    constraints = [(tuple(index[key]),exact) for key,exact,_ in obligations]
    shortages = [uid for i,uid in enumerate(r['unit_ids']) if r['capacity'][i]<r['counts'][i]]
    missing = [rule for (key,_,rule) in obligations if not index[key]]
    pending = [rule for rule in rules['hard'] if rule['stage']!='3B']
    report = dict(project_id=rules['project_id'],term_id=data['term_id'],persisted=False,solver_ready=False,
                  totals=r['totals'],units=len(r['counts']),required_blocks=sum(r['counts']),candidates=len(r['candidates']),
                  applied_hard=len(rules['hard'])-len(pending),pending_hard=len(pending),pending_soft=len(rules['soft']),
                  blocked=len(rules['blocked']),occupied=len(rules['occupied']),obligations=len(obligations),
                  insufficient_disjoint_capacity=shortages,missing_obligations=missing,step3b_precheck_ok=not shortages and not missing)
    return r,constraints,report


def load_project(path, project_id):
    with closing(connect(path)) as c:
        c.execute('BEGIN'); validate(c); c.row_factory=sqlite3.Row
        rules=inventory(c,project_id)
        data=term_snapshot(c,rules['term_id'])
        return compile_hard(data,rules)


def model_for_project(path, project_id):
    r, constraints, report = load_project(path,project_id)
    model, variables = build_model(r['counts'],r['candidates'])
    for indices,exact in constraints:
        total=sum(variables[i] for i in indices)
        model.Add(total==1 if exact else total>=1)
    return report,model,variables


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('project',type=int); a=p.parse_args()
    _,_,report=load_project(a.database,a.project)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    raise SystemExit(0 if report['step3b_precheck_ok'] else 2)
