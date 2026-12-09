"""Teacher penalty expressions, without installing an objective or writing data."""
from collections import defaultdict, Counter
from teacher_objective100 import add_daily_balance
from teacher_limits import LIMITS, SOFT


def add_teacher_soft(model, variables, data, adapted, audit):
    if not audit['audit_valid'] or audit['term_id'] != data['term_id']:
        raise ValueError('Invalid soft audit')
    candidates = adapted['candidates']
    if len(variables) != len(candidates):
        raise ValueError('Candidate variable mismatch')
    groups = defaultdict(dict)
    for s in data['slots']:
        groups[s['day'], s['session']][s['period']] = s['id']
    resources = defaultdict(list)
    for c, v in zip(candidates, variables):
        for k,t,s in set(c.resources):
            if k == 'teacher': resources[t,s].append(v)
    terms = defaultdict(list)
    for t in audit['terms']:
        if t['source'] != 'teacher_limits' or not t['applicable']: continue
        if t['rule'] not in LIMITS.keys() | SOFT: raise ValueError('Unknown teacher soft rule')
        terms[t['target_id']].append(t)
    result = []
    def active(vs):
        b = model.NewBoolVar('soft_active'); model.AddMaxEquality(b, vs or [0]); return b
    def excess(expr, limit):
        v = model.NewIntVar(0, 1000, 'soft_excess'); model.AddMaxEquality(v,[0,expr-limit]); return v
    for tid, entries in terms.items():
        sessions=[]; days=defaultdict(list); gaps=[]; sequences=[]
        for (day,session), pos in sorted(groups.items()):
            vs=[]
            for n in range(min(pos),max(pos)+1):
                v=model.NewBoolVar('soft_teach'); model.Add(v==sum(resources[tid,pos.get(n)])); vs.append(v)
            on=active(vs); total=sum(vs); sessions.append(on); days[day].append((on,total)); sequences.append((vs,on,total))
            gs=[]
            for j in range(1,len(vs)-1):
                a,b=active(vs[:j]),active(vs[j+1:]); g=model.NewBoolVar('soft_gap')
                model.Add(g<=a); model.Add(g<=b); model.Add(g<=1-vs[j]); model.Add(g>=a+b-vs[j]-1); gs.append(g)
            gaps.append(sum(gs))
        daily=[(active([a for a,_ in e]),sum(n for _,n in e)) for e in days.values()]
        for t in entries:
            k=t['rule']; limit=t['config'].get('value'); parts=[]
            if k=='compact': parts=gaps
            elif k=='compact_week': parts=sessions
            elif k=='spread': parts=[add_daily_balance(model,daily)] if daily else []
            elif k=='avoid_both': parts=[sum(a for a,_ in e)-on for e,(on,_) in zip(days.values(),daily)]
            elif k=='avoid_single':
                for _,_,n in sequences:
                    b=model.NewBoolVar('soft_single'); model.Add(n==1).OnlyEnforceIf(b); model.Add(n!=1).OnlyEnforceIf(b.Not()); parts.append(b)
            elif k in ('max_session','avoid_overload'): parts=[excess(n,limit) for _,_,n in sequences]
            elif k=='min_session': parts=[excess(limit*on-n,0) for _,on,n in sequences]
            elif k=='max_run': parts=[excess(sum(vs[j:j+limit+1]),limit) for vs,_,_ in sequences for j in range(len(vs)-limit)]
            elif k=='max_gap_session': parts=[excess(n,limit) for n in gaps]
            elif k=='max_gap_week': parts=[excess(sum(gaps),limit)]
            elif k=='max_sessions': parts=[excess(sum(sessions),limit)]
            elif k=='max_days': parts=[excess(sum(a for a,_ in daily),limit)]
            elif k=='max_day': parts=[excess(n,limit) for _,n in daily]
            result.append((t,sum(parts)))
    return result


def run(path, project, seconds=30, teacher=None, new_limit=None):
    import sqlite3
    from contextlib import closing
    from flexible_repository11 import connect,validate,term_snapshot
    from flexible_hard_constraints11 import inventory
    from flexible_hard_integration11 import compile_hard
    from flexible_advanced_hard11 import add_advanced
    from flexible_preflight11 import changed_rules
    from flexible_soft_audit11 import audit
    from flexible_certification11 import validate_selection
    from solver_integration11 import build_model
    from ortools.sat.python import cp_model
    if not 0<seconds<=120 or (teacher is None)!=(new_limit is None): raise ValueError('Invalid trial arguments')
    with closing(connect(path)) as c:
        c.execute('BEGIN'); validate(c); c.row_factory=sqlite3.Row; rules=inventory(c,project); data=term_snapshot(c,rules['term_id'])
    adapted, obligations, baseline=compile_hard(data,rules)
    if teacher is not None: rules=changed_rules(rules,teacher,new_limit)
    report=audit(data,rules)
    model,vs=build_model(adapted['counts'],adapted['candidates'])
    for ix,exact in obligations:
        n=sum(vs[i] for i in ix); model.Add(n==1 if exact else n>=1)
    add_advanced(model,vs,data,adapted,rules)
    terms=add_teacher_soft(model,vs,data,adapted,report)
    error=model.Validate()
    if error: raise ValueError(error)
    solver=cp_model.CpSolver(); solver.parameters.max_time_in_seconds=seconds; solver.parameters.num_search_workers=4
    status=solver.Solve(model); values=[]; validation=None
    if status in (cp_model.OPTIMAL,cp_model.FEASIBLE):
        validation=validate_selection(data,rules,[(c.unit,c.slots) for c,v in zip(adapted['candidates'],vs) if solver.Value(v)],'legacy')
        for t,e in terms:
            raw=solver.Value(e) if not isinstance(e,int) else e
            values.append(dict(target_id=t['target_id'],rule=t['rule'],raw=raw,coefficient=t['coefficient'],weighted=raw*t['coefficient']))
    return dict(status=solver.StatusName(status),baseline_report=baseline,validation=validation,teacher_terms=len(terms),inactive_teacher_terms=sum(t['source']=='teacher_limits' and not t['applicable'] for t in report['terms']),counts=dict(Counter(t['rule'] for t,_ in terms)),penalties=values,total_weighted=sum(t['weighted'] for t in values) if validation else None,trial=teacher is not None,teacher_id=teacher,new_limit=new_limit,persisted=False,objective_ready=False,solver_ready=False)


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('project',type=int); p.add_argument('--seconds',type=float,default=30); p.add_argument('--teacher',type=int); p.add_argument('--new-limit',type=int); a=p.parse_args()
    r=run(a.database,a.project,a.seconds,a.teacher,a.new_limit); print(json.dumps(r,ensure_ascii=False,indent=2)); raise SystemExit(0 if r['validation'] and r['validation']['valid'] else 2)
