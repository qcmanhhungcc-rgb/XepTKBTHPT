"""Step 3C initial coverage: teacher load and legacy morning pairs.
Unsupported rules fail closed; never a production scheduling entrypoint.
"""
from collections import defaultdict
from contextlib import closing
import sqlite3
from flexible_repository11 import connect, validate, term_snapshot
from flexible_hard_constraints11 import inventory
from flexible_hard_integration11 import compile_hard
from solver_integration11 import build_model
from flexible_class_subject11 import CLASS_LIMITS, SUBJECT_LIMITS, add_class_subject


BASIC_LIMITS = ("Tối đa tiết mỗi ngày", "Tối đa tiết mỗi buổi")

def basic_buckets(data, candidates, rule):
    """Candidate indices per actual period; shared subject counted once."""
    slots = {s["id"]: s for s in data["slots"]}
    aa = {a["assignment_id"]: a for a in data["assignments"]}
    pp = {p["plan_id"]: p for p in data["plans"]}
    buckets = defaultdict(list)
    kind, target = rule["kind"], rule["target_id"]
    for i, c in enumerate(candidates):
        if kind == "subject":
            matches = any(pp[aa[a]["plan_id"]]["subject_id"] == target for a in data["units"][c.unit]["assignment_ids"])
            ids = c.slots if matches else ()
        else:
            ids = {sid for k,t,sid in c.resources if k == kind and t == target}
        for sid in ids:
            s = slots[sid]
            key = (s["day"], s["session"] if rule["rule"] == BASIC_LIMITS[1] else "")
            buckets[key].append(i)
    return dict(buckets)

def classify(rules):
    supported, pending = [], []
    for r in rules['hard']:
        if r['stage'] == '3B': continue
        if (r['source']=='teacher_limits' and r['rule'] in ('max_session','max_day','min_session','max_run','max_sessions','max_days','max_gap_session','max_gap_week','avoid_overload')) or (r['source'] in ('teacher_rules','class_rules','subject_rules','room_rules') and r.get('rule') in BASIC_LIMITS) or r['source']=='double_period_rules' or (r['source']=='class_limits' and r.get('rule') in CLASS_LIMITS) or (r['source']=='subject_limits' and r.get('rule') in SUBJECT_LIMITS):
            supported.append(r)
        else: pending.append(r)
    return supported,pending


def add_advanced(model, variables, data, adapted, rules, *, morning_policy=True):
    supported,pending=classify(rules)
    if pending: raise ValueError('Unsupported hard rules: '+str([(r['source'],r.get('rule')) for r in pending]))
    slots={s['id']:s for s in data['slots']}
    groups=defaultdict(dict)
    for sid,s in slots.items(): groups[s['day'],s['session']][s['period']]=sid
    resources=defaultdict(list); subject=defaultdict(list); eligible=set()
    aa={a['assignment_id']:a for a in data['assignments']}; pp={p['plan_id']:p for p in data['plans']}
    for u in data['units']:
        if morning_policy and u['block_length']!=1 and u['session']!='Chiều':
            raise ValueError('Flexible morning blocks require an explicit pair policy')
        for aid in u['assignment_ids']:
            p=pp[aa[aid]['plan_id']]
            if p['activity']=='Chính khóa' and p['session']!='Chiều': eligible.add((p['class_id'],p['subject_id']))
    for c,v in zip(adapted['candidates'],variables):
        for k,t,s in c.resources:
            if k=='teacher': resources[t,s].append(v)
        for aid in data['units'][c.unit]['assignment_ids']:
            p=pp[aa[aid]['plan_id']]
            for sid in c.slots:
                if slots[sid]['session']=='Sáng': subject[p['class_id'],p['subject_id'],sid].append(v)
    def active(vs):
        b=model.NewBoolVar('active'); model.AddMaxEquality(b,vs or [0]); return b
    configs=defaultdict(dict); doubles={}
    for r in supported:
        if r['source']=='teacher_limits': configs[r['target_id']][r['rule']]=r['config']['value']
        elif r['source'] in ('class_limits','subject_limits'): continue
        elif r['source'] != 'double_period_rules':
            for indices in basic_buckets(data, adapted['candidates'], r).values():
                model.Add(sum(variables[i] for i in indices) <= r['value'])
        else:
            o=r['original']; sid=o['subject_id']
            if sid in doubles: raise ValueError('Duplicate double rule')
            doubles[sid]=o['pairs']
    for tid,cfg in configs.items():
        days=defaultdict(list); ons=[]; gaps=[]
        def upper(k,x):
            if k in cfg: model.Add(x<=cfg[k])
        for (day,session),pos in groups.items():
            vs=[]
            for n in range(min(pos),max(pos)+1):
                v=model.NewBoolVar('teach'); model.Add(v==sum(resources[tid,pos.get(n)])); vs.append(v)
            on=active(vs); ons.append(on); days[day].append((on,sum(vs)))
            upper('max_session',sum(vs))
            upper('avoid_overload',sum(vs))
            if 'min_session' in cfg: model.Add(sum(vs)>=cfg['min_session']*on)
            if 'max_run' in cfg:
                n=cfg['max_run']+1
                for j in range(len(vs)-n+1): upper('max_run',sum(vs[j:j+n]))
            gs=[]
            if 'max_gap_session' in cfg or 'max_gap_week' in cfg:
                for j in range(1,len(vs)-1):
                    a,b=active(vs[:j]),active(vs[j+1:]); g=model.NewBoolVar('gap')
                    model.Add(g<=a); model.Add(g<=b); model.Add(g<=1-vs[j]); model.Add(g>=a+b-vs[j]-1); gs.append(g)
                upper('max_gap_session',sum(gs)); gaps.extend(gs)
        upper('max_sessions',sum(ons)); upper('max_gap_week',sum(gaps))
        for entries in days.values(): upper('max_day',sum(n for _,n in entries))
        upper('max_days',sum(active([a for a,_ in entries]) for entries in days.values()))
    add_class_subject(model, variables, data, adapted, rules['hard'])
    if not morning_policy: return
    pairs=defaultdict(list)
    for cl,sub in eligible | {(cl,sub) for cl,sub,_ in subject}:
        for (day,session),pos in groups.items():
            if session!='Sáng': continue
            vs={n:sum(subject[cl,sub,sid]) for n,sid in pos.items()}
            if not doubles.get(sub): model.Add(sum(vs.values())<=1); continue
            ps=[]
            for n in vs:
                if n+1 not in vs: continue
                b=model.NewBoolVar('pair'); model.Add(b<=vs[n]); model.Add(b<=vs[n+1]); model.Add(b>=vs[n]+vs[n+1]-1); ps.append(b)
            model.Add(sum(vs.values())<=2); model.Add(sum(vs.values())<=1+sum(ps)); pairs[cl,sub].extend(ps)
        if (cl,sub) in eligible: model.Add(sum(pairs[cl,sub])==doubles.get(sub,0))


def model_for_project(path,project_id):
    with closing(connect(path)) as c:
        c.execute('BEGIN'); validate(c); c.row_factory=sqlite3.Row
        rules=inventory(c,project_id); data=term_snapshot(c,rules['term_id'])
        r, obligations, report=compile_hard(data,rules)
    model,variables=build_model(r['counts'],r['candidates'])
    for indices,exact in obligations:
        total=sum(variables[i] for i in indices); model.Add(total==1 if exact else total>=1)
    add_advanced(model,variables,data,r,rules)
    report.update(applied_hard=len(rules['hard']),pending_hard=0,legacy_morning_policy=True,solver_ready=False)
    return report,model,variables


if __name__=='__main__':
    import argparse,json
    from ortools.sat.python import cp_model
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('project',type=int); a=p.parse_args()
    report,model,variables=model_for_project(a.database,a.project)
    error=model.Validate()
    if error: raise ValueError(error)
    solver=cp_model.CpSolver(); solver.parameters.max_time_in_seconds=60; solver.parameters.num_search_workers=4
    status=solver.Solve(model); report['status']=solver.StatusName(status); report['wall_time']=solver.WallTime()
    if status in (cp_model.FEASIBLE,cp_model.OPTIMAL): report['selected_blocks']=sum(solver.Value(v) for v in variables)
    print(json.dumps(report,ensure_ascii=False,indent=2))
