"""Read-only experimental weighted optimization; never publishes a timetable."""
from collections import defaultdict
from flexible_objective_verify11 import score
from flexible_objective_control11 import solve_controlled, summarize, position_score, validate_seconds, validate_objective_bound
from flexible_teacher_soft11 import add_teacher_soft
from flexible_class_subject_soft11 import add_class_subject_soft
from flexible_reserve_pairs11 import member_index


def add_objective(model, variables, data, adapted, audit, rules):
    if not audit['audit_valid'] or audit['term_id'] != data['term_id']:
        raise ValueError('Invalid soft audit')
    if model.has_objective() or len(variables) != len(adapted['candidates']):
        raise ValueError('Existing objective or candidate mismatch')
    active = []
    seen = set()
    for t in audit['terms']:
        key = (t['source'], t['target_id'], t['rule'], t.get('slot_id'))
        if key in seen: raise ValueError('Duplicate objective term')
        seen.add(key)
        if type(t['coefficient']) is not int or abs(t['coefficient']) > (1 << 53) - 1: raise ValueError('Invalid coefficient')
        if t['applicable'] and t['coefficient']: active.append(t)
    filtered = dict(audit, terms=active)
    terms = add_teacher_soft(model, variables, data, adapted, filtered)
    terms += add_class_subject_soft(model, variables, data, adapted, filtered, rules['occupied'])
    index = member_index(data)
    resources = defaultdict(list)
    for c,v in zip(adapted['candidates'], variables):
        keys = set(c.resources)
        keys.update(('subject', p['subject_id'], s) for p in index[c.unit] for s in c.slots)
        for key in keys: resources[key].append(v)
    slots = {s['id']:s for s in data['slots']}
    blocked = set(map(tuple, rules['blocked']))
    for t in active:
        src, target = t['source'], t['target_id']
        if src in ('teacher_limits','class_limits','subject_limits'): continue
        if src in ('teacher_rules','class_rules','subject_rules','room_rules'):
            if t['rule'] not in ('Hạn chế tiết','Ưu tiên tiết'): raise ValueError('Unknown position rule')
            terms.append((t,sum(resources[src[:-6],target,t['slot_id']])))
        elif src == 'reserve_rules':
            cfg = t['config']; parts = []
            for sid,s in slots.items():
                vs = resources['subject',target,sid]
                if not vs: continue
                on = model.new_bool_var('reserve_active'); model.add_max_equality(on,vs)
                available = []
                for teacher in data['teachers']:
                    tid = teacher['id']
                    if teacher['subject_id'] != target or ('teacher',tid,sid) in blocked: continue
                    busy = sum(resources['teacher',tid,sid])
                    if not cfg['present']: available.append(1-busy); continue
                    other = [v for oid,o in slots.items() if oid != sid and (o['day'],o['session']) == (s['day'],s['session']) for v in resources['teacher',tid,oid]]
                    if not other: continue
                    present = model.new_bool_var('reserve_present'); model.add_max_equality(present,other)
                    free = model.new_bool_var('reserve_free'); model.add(free<=present); model.add(free<=1-busy); model.add(free>=present-busy); available.append(free)
                short = model.new_int_var(0,cfg['value'],'reserve_short')
                model.add_max_equality(short,[0,cfg['value']*on-sum(available)])
                parts.append(short)
            terms.append((t,sum(parts)))
        else: raise ValueError('Unsupported objective source: '+src)
    if terms: model.minimize(sum(t['coefficient']*e for t,e in terms))
    if terms: validate_objective_bound(model)
    error = model.validate()
    if error: raise ValueError(error)
    return terms


def run(path, project, seconds=30, policy='legacy', cancel=None):
    import sqlite3
    from contextlib import closing
    from ortools.sat.python import cp_model
    from flexible_repository11 import connect, validate, term_snapshot
    from flexible_hard_constraints11 import inventory
    from flexible_hard_integration11 import compile_hard
    from flexible_advanced_hard11 import add_advanced
    from flexible_soft_audit11 import audit
    from flexible_certification11 import validate_selection
    from solver_integration11 import build_model
    validate_seconds(seconds)
    if policy not in ('legacy','flexible'): raise ValueError('Invalid optimization arguments')
    with closing(connect(path)) as c:
        c.execute('BEGIN'); validate(c); c.row_factory=sqlite3.Row
        rules=inventory(c,project); data=term_snapshot(c,rules['term_id'])
    adapted, obligations, baseline=compile_hard(data,rules)
    model,vs=build_model(adapted['counts'],adapted['candidates'])
    for ix,exact in obligations:
        n=sum(vs[i] for i in ix); model.add(n==1 if exact else n>=1)
    add_advanced(model,vs,data,adapted,rules,pair_policy=policy)
    terms=add_objective(model,vs,data,adapted,audit(data,rules),rules)
    solver,status,cancelled=solve_controlled(model,seconds,cancel); values=[]; certification=None
    verified=False; selected=[]
    if status in (cp_model.OPTIMAL,cp_model.FEASIBLE):
        selected=[c for c,v in zip(adapted['candidates'],vs) if solver.value(v)]
        certification=validate_selection(data,rules,[(c.unit,c.slots) for c in selected],policy)
        verified=True
        for t,e in terms:
            raw=e if isinstance(e,int) else solver.value(e)
            expected = score(data,rules,selected,t)
            verified = verified and raw == expected
            values.append(dict(source=t['source'],target_id=t['target_id'],class_id=t.get('class_id'),slot_id=t.get('slot_id'),rule=t['rule'],raw=raw,independent_raw=expected,coefficient=t['coefficient'],weighted=raw*t['coefficient']))
    groups=summarize(values)
    total=sum(groups.values())
    if certification:
        verified = verified and abs(total) < (1 << 53) and total == solver.objective_value
    return dict(cancelled=cancelled, objective_arithmetic_verified=verified, independent_position_verified=verified, independent_soft_verified=verified, selection_gate_pass=bool(certification and certification['valid'] and verified), breakdown=groups, selected=[dict(unit=c.unit,slots=c.slots) for c in selected] if certification and certification['valid'] and verified else [], status=solver.status_name(status),baseline_report=baseline,validation=certification,penalties=values,total_weighted=sum(t['weighted'] for t in values) if certification else None,objective_ready=True,solver_ready=False,persisted=False,policy=policy)


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('project',type=int); p.add_argument('--seconds',type=float,default=30); p.add_argument('--policy',choices=['legacy','flexible'],default='legacy'); a=p.parse_args()
    r=run(a.database,a.project,a.seconds,a.policy); print(json.dumps(r,ensure_ascii=False,indent=2)); raise SystemExit(0 if r['selection_gate_pass'] else 2)
