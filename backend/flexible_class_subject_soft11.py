"""Class and per-class subject soft expressions; no objective or persistence."""
from collections import defaultdict
from class_limits import LIMITS as CL, SOFT as CS
from subject_limits import LIMITS as SL, SOFT as SS


def add_class_subject_soft(model, variables, data, adapted, audit, occupied=()):
    if not audit['audit_valid'] or audit['term_id'] != data['term_id']:
        raise ValueError('Invalid soft audit')
    candidates = adapted['candidates']
    if len(variables) != len(candidates):
        raise ValueError('Candidate variable mismatch')
    groups = defaultdict(dict)
    for s in data['slots']:
        groups[s['day'], s['session']][s['period']] = s['id']
    aa = {a['assignment_id']: a for a in data['assignments']}
    pp = {p['plan_id']: p for p in data['plans']}
    members = [{(pp[aa[a]['plan_id']]['class_id'], pp[aa[a]['plan_id']]['subject_id']) for a in u['assignment_ids']} for u in data['units']]
    cv, sv = defaultdict(list), defaultdict(list)
    for c,v in zip(candidates, variables):
        for cl,sub in members[c.unit]:
            for sid in c.slots: sv[cl,sub,sid].append(v)
        for cl in {cl for cl,sub in members[c.unit]}:
            for sid in c.slots: cv[cl,sid].append(v)
    occupied = set(map(tuple,occupied))
    terms = defaultdict(list)
    for t in audit['terms']:
        src=t['source']
        if src not in ('class_limits','subject_limits') or not t['applicable']: continue
        if t['rule'] not in (CL.keys() | CS if src=='class_limits' else SL.keys() | SS):
            raise ValueError('Unknown class/subject soft rule')
        terms[src,t['target_id']].append(t)
    def active(vs):
        b=model.NewBoolVar('cs_soft_active'); model.AddMaxEquality(b,list(vs) or [0]); return b
    def excess(e):
        v=model.NewIntVar(0,1000,'cs_soft_excess'); model.AddMaxEquality(v,[0,e]); return v
    def both(a,b):
        v=model.NewBoolVar('cs_soft_both'); model.Add(v<=a); model.Add(v<=b); model.Add(v>=a+b-1); return v
    result=[]
    for cl in sorted({cl for pairs in members for cl,sub in pairs}):
        entries=terms['class_limits',cl]
        if not entries: continue
        days=defaultdict(list); seq=[]; gaps=[]; starts=[]; early=[]
        for (day,session),pos in sorted(groups.items()):
            vs=[]
            for n in range(min(pos),max(pos)+1):
                sid=pos.get(n); v=model.NewBoolVar('cs_soft_class')
                model.Add(v==(1 if (cl,sid) in occupied else sum(cv[cl,sid]))); vs.append(v)
            on=active(vs); total=sum(vs); seq.append((vs,on,total)); days[day].append((on,total))
            starts.append(on-(vs[0] if min(pos)==1 else 0)); early.extend(j*v for j,v in enumerate(vs))
            gs=[]
            for j in range(1,len(vs)-1):
                a,b=active(vs[:j]),active(vs[j+1:]); g=model.NewBoolVar('cs_soft_gap')
                model.Add(g<=a); model.Add(g<=b); model.Add(g<=1-vs[j]); model.Add(g>=a+b-vs[j]-1); gs.append(g)
            gaps.append(sum(gs))
        ons=[on for _,on,_ in seq]; daily=[(active([a for a,_ in e]),sum(n for _,n in e)) for e in days.values()]
        for t in entries:
            k=t['rule']; lim=t['config'].get('value'); parts=[]
            if k in ('compact','no_gap'): parts=gaps
            elif k=='compact_week': parts=ons
            elif k=='start_first': parts=starts
            elif k=='early_finish': parts=early
            elif k=='spread':
                for i,(a,n) in enumerate(daily):
                    for b,m in daily[i+1:]:
                        v=model.NewIntVar(0,1000,'cs_soft_spread'); model.AddMaxEquality(v,[0,n-m-100*(2-a-b),m-n-100*(2-a-b)]); parts.append(v)
            elif k=='avoid_both': parts=[sum(a for a,_ in e)-on for e,(on,_) in zip(days.values(),daily)]
            elif k=='max_session': parts=[excess(n-lim) for _,_,n in seq]
            elif k=='min_session': parts=[excess(lim*on-n) for _,on,n in seq]
            elif k=='max_run': parts=[excess(sum(vs[j:j+lim+1])-lim) for vs,_,_ in seq for j in range(len(vs)-lim)]
            elif k=='max_gap_session': parts=[excess(n-lim) for n in gaps]
            elif k=='max_gap_week': parts=[excess(sum(gaps)-lim)]
            elif k=='max_sessions': parts=[excess(sum(ons)-lim)]
            elif k=='min_sessions': parts=[excess(lim-sum(ons))]
            elif k=='max_days': parts=[excess(sum(a for a,_ in daily)-lim)]
            elif k=='max_day': parts=[excess(n-lim) for _,n in daily]
            result.append((dict(t,class_id=cl),sum(parts)))
    for cl,sub in sorted(set().union(*members)):
        entries=terms['subject_limits',sub]
        if not entries: continue
        days=defaultdict(list); sessions=[]; early=[]; late=[]
        for (day,session),pos in sorted(groups.items()):
            vs=[]
            for n,sid in pos.items():
                v=sv[cl,sub,sid]; vs.extend(v); early.extend((n-1)*x for x in v); late.extend((max(pos)-n)*x for x in v)
            sessions.append(sum(vs)); days[day].extend(vs)
        ons={d:active(vs) for d,vs in days.items()}
        for t in entries:
            k=t['rule']; lim=t['config'].get('value'); parts=[]
            if k=='early': parts=early
            elif k=='late': parts=late
            elif k=='max_session': parts=[excess(n-lim) for n in sessions]
            elif k=='max_day': parts=[excess(sum(vs)-lim) for vs in days.values()]
            elif k=='min_days': parts=[excess(lim-sum(ons.values()))]
            elif k=='max_days': parts=[excess(sum(ons.values())-lim)]
            elif k in ('spread','min_distance'):
                threshold=3 if k=='spread' else lim
                parts=[both(a,b)*(threshold-(other-day)) for day,a in ons.items() for other,b in ons.items() if 0<other-day<threshold]
                if k=='spread': parts.append(-3*sum(ons.values()))
            result.append((dict(t,class_id=cl),sum(parts)))
    return result


def run(path, project, seconds=30, teacher=None, new_limit=None):
    import sqlite3
    from collections import Counter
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
    from flexible_teacher_soft11 import add_teacher_soft
    teacher_terms=add_teacher_soft(model,vs,data,adapted,report)
    terms=teacher_terms+add_class_subject_soft(model,vs,data,adapted,report,rules['occupied'])
    error=model.Validate()
    if error: raise ValueError(error)
    solver=cp_model.CpSolver(); solver.parameters.max_time_in_seconds=seconds; solver.parameters.num_search_workers=4
    status=solver.Solve(model); values=[]; validation=None
    if status in (cp_model.OPTIMAL,cp_model.FEASIBLE):
        validation=validate_selection(data,rules,[(c.unit,c.slots) for c,v in zip(adapted['candidates'],vs) if solver.Value(v)],'legacy')
        for t,e in terms:
            raw=solver.Value(e) if not isinstance(e,int) else e
            values.append(dict(source=t['source'],class_id=t.get('class_id'),target_id=t['target_id'],rule=t['rule'],raw=raw,coefficient=t['coefficient'],weighted=raw*t['coefficient']))
    return dict(status=solver.StatusName(status),baseline_report=baseline,validation=validation,teacher_terms=len(teacher_terms),class_subject_terms=len(terms)-len(teacher_terms),inactive_teacher_terms=sum(t['source']=='teacher_limits' and not t['applicable'] for t in report['terms']),counts=dict(Counter(t['rule'] for t,_ in terms)),penalties=values,total_weighted=sum(t['weighted'] for t in values) if validation else None,trial=teacher is not None,teacher_id=teacher,new_limit=new_limit,persisted=False,objective_ready=False,solver_ready=False)


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('project',type=int); p.add_argument('--seconds',type=float,default=30); p.add_argument('--teacher',type=int); p.add_argument('--new-limit',type=int); a=p.parse_args()
    r=run(a.database,a.project,a.seconds,a.teacher,a.new_limit); print(json.dumps(r,ensure_ascii=False,indent=2)); raise SystemExit(0 if r['validation'] and r['validation']['valid'] else 2)
