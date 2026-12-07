"""Read-only teacher capacity bounds and independent full-model relaxation trials."""
from collections import defaultdict
from contextlib import closing
from copy import deepcopy
import sqlite3
from flexible_repository11 import connect, validate, term_snapshot
from flexible_hard_constraints11 import inventory
from flexible_hard_integration11 import compile_hard
from flexible_advanced_hard11 import classify, add_advanced
from solver_integration11 import build_model


def capacity_report(data, adapted, rules, names=None):
    names = names or {}
    slots = {s['id']: s for s in data['slots']}
    assignments = {a['assignment_id']: a for a in data['assignments']}
    required = defaultdict(int)
    for u in data['units']:
        teachers = {assignments[a]['teacher_id'] for a in u['assignment_ids']}
        for t in teachers:
            required[t] += u['actual_periods']
    available = defaultdict(lambda: defaultdict(set))
    for candidate in adapted['candidates']:
        for kind, tid, sid in candidate.resources:
            if kind == 'teacher':
                s = slots[sid]
                available[tid][s['day'], s['session']].add(sid)
    limits = {}
    for r in rules['hard']:
        if r['source'] == 'teacher_limits' and r.get('rule') == 'max_session':
            tid = r['target_id']
            if tid in limits: raise ValueError('Duplicate max_session rule')
            limits[tid] = r['config']['value']
    rows = []
    for tid in sorted(required.keys() | names.keys()):
        sizes = [len(v) for v in available[tid].values()]
        limit = limits.get(tid)
        bound = sum(min(n, limit) if limit is not None else n for n in sizes)
        need = required[tid]
        proposal = None
        if bound < need and limit is not None:
            proposal = next((k for k in range(limit+1, max(sizes, default=0)+1)
                             if sum(min(n,k) for n in sizes) >= need), None)
        rows.append(dict(teacher_id=tid, teacher_name=names.get(tid), required_periods=need,
                         max_session=limit, available_sessions=len(sizes), capacity_upper_bound=bound,
                         deficit=max(0,need-bound), proposed_max_session=proposal,
                         sessions=[dict(day=d,session=s,available_slots=len(v)) for (d,s),v in sorted(available[tid].items())]))
    return rows


def changed_rules(rules, tid, value):
    result = deepcopy(rules)
    matches = [r for r in result['hard'] if r['source']=='teacher_limits' and r.get('rule')=='max_session' and r['target_id']==tid]
    if len(matches)!=1 or type(value) is not int or not matches[0]['config']['value'] < value <= 10:
        raise ValueError('Invalid relaxation')
    matches[0]['config']['value'] = value
    return result


def verify(data, adapted, obligations, rules, seconds):
    from ortools.sat.python import cp_model
    model, vs = build_model(adapted['counts'], adapted['candidates'])
    for ix, exact in obligations:
        total = sum(vs[i] for i in ix)
        model.Add(total == 1 if exact else total >= 1)
    add_advanced(model, vs, data, adapted, rules)
    error = model.Validate()
    if error: raise ValueError(error)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.num_search_workers = 4
    status = solver.Solve(model)
    selected = sum(solver.Value(v) for v in vs) if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else None
    return dict(status=solver.StatusName(status), selected_blocks=selected, wall_time=solver.WallTime(),
                verified=selected == sum(adapted['counts']) and status in (cp_model.OPTIMAL, cp_model.FEASIBLE))


def diagnose(path, project_id, seconds=30, budget=10):
    if not 0 < seconds <= 120 or not 0 <= budget <= 100: raise ValueError('Invalid budget')
    with closing(connect(path)) as c:
        c.execute('BEGIN'); validate(c); c.row_factory=sqlite3.Row
        rules=inventory(c,project_id); data=term_snapshot(c,rules['term_id'])
        adapted, obligations, report=compile_hard(data,rules)
        names={r['id']:r['name'] for r in c.execute('SELECT id,name FROM teachers')}
    rows=capacity_report(data,adapted,rules,names)
    conflicts=[r for r in rows if r['deficit']]
    pending=classify(rules)[1]
    baseline=None; trials=[]
    if not pending:
        baseline=verify(data,adapted,obligations,rules,seconds)
        if baseline['status']=='INFEASIBLE':
            for r in [x for x in conflicts if x['proposed_max_session'] is not None][:budget]:
                tid=r['teacher_id']; value=r['proposed_max_session']
                trial=verify(data,adapted,obligations,changed_rules(rules,tid,value),seconds)
                trials.append(dict(teacher_id=tid,old_limit=r['max_session'],new_limit=value,**trial))
    return dict(persisted=False,solver_ready=False,diagnostic_only=True,baseline_report=report,
                teachers=rows,conflicts=conflicts,unsupported_hard=len(pending),baseline=baseline,trials=trials)


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('project',type=int)
    p.add_argument('--seconds',type=float,default=30); p.add_argument('--budget',type=int,default=10)
    a=p.parse_args(); print(json.dumps(diagnose(a.database,a.project,a.seconds,a.budget),ensure_ascii=False,indent=2))
