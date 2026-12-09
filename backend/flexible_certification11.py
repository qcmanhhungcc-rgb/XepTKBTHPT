"""Independent selected-placement verification; no database writes or production certification."""
from collections import Counter, defaultdict
from contextlib import closing
import sqlite3


def validate_selection(data, rules, placements, policy='legacy'):
    errors=[]
    def check(ok, label):
        if not ok: errors.append(label)
    if policy not in ('legacy','flexible'): raise ValueError('Unknown policy')
    slots={s['id']:s for s in data['slots']}; units=data['units']
    aa={a['assignment_id']:a for a in data['assignments']}; pp={p['plan_id']:p for p in data['plans']}
    used=Counter(); counts=Counter(); assignment=Counter(); pair=defaultdict(list); cs=set(); teachers=set(); subjects=set()
    occupied={tuple(x) for x in rules['occupied']}; blocked={tuple(x) for x in rules['blocked']}
    for i,u in enumerate(units):
        for aid in u['assignment_ids']:
            a=aa[aid]; p=pp[a['plan_id']]; cs.add(p['class_id']); teachers.add(a['teacher_id']); subjects.add((p['class_id'],p['subject_id']))
    per_subject=Counter()
    for i, ids in placements:
        if type(i) is not int or not 0<=i<len(units) or any(s not in slots for s in ids):
            errors.append('unknown placement'); continue
        u=units[i]; ss=[slots[s] for s in ids]; counts[i]+=len(ids)
        check(len(ids)==u['block_length'] and bool(ids),'block length')
        if not ss: continue
        first=ss[0]
        check(all((s['day'],s['session'],s['period'])==(first['day'],first['session'],first['period']+j) for j,s in enumerate(ss)), 'block continuity')
        check(all(u['session'] in ('Cả hai',s['session']) and s['activity'] in (None,'','Linh hoạt',u['activity']) for s in ss),'slot compatibility')
        if u['legacy_c123']: check(first['session']=='Chiều' and [s['period'] for s in ss]==[1,2,3],'legacy C123')
        targets=set(); members=[]
        for aid in u['assignment_ids']:
            a=aa[aid]; p=pp[a['plan_id']]; assignment[aid]+=len(ids); members.append(p)
            targets.update((k,t) for k,t in [('assignment',aid),('class',p['class_id']),('teacher',a['teacher_id']),('room',a['room_id']),('subject',p['subject_id'])] if t is not None)
        for sid in ids:
            for k,t in targets:
                used[k,t,sid]+=1; check((k,t,sid) not in blocked,'blocked resource')
                if k=='class': check((t,sid) not in occupied,'class activity overlap')
            s=slots[sid]
            for p in members:
                cl,sub=p['class_id'],p['subject_id']; per_subject[cl,sub,sid]+=1
                if s['session']=='Sáng': pair[cl,sub,s['day']].append((s['period'],i,p['activity']))
    for i,u in enumerate(units): check(counts[i]==u['actual_periods'],'unit quantity')
    for aid,a in aa.items(): check(assignment[aid]==a['actual_periods'],'assignment quantity')
    check(all(n<=1 for (k,t,s),n in used.items() if k in ('class','teacher','room')),'resource collision')
    groups=defaultdict(list)
    for sid,s in slots.items(): groups[s['day'],s['session']].append(sid)
    def limits(cfg, load):
        days=Counter(); sessions=0; gaps=0
        for (day,session),ids in groups.items():
            pos={slots[s]['period']:load(s) for s in ids}; seq=[pos.get(n,0) for n in range(min(pos),max(pos)+1)]; total=sum(seq); days[day]+=total; sessions+=bool(total)
            active=[j for j,v in enumerate(seq) if v]; gap=sum(not v for v in seq[active[0]:active[-1]+1]) if active else 0; gaps+=gap
            run=best=0
            for v in seq: run=run+1 if v else 0; best=max(best,run)
            for key,val in [('max_session',total),('avoid_overload',total),('max_run',best),('max_gap_session',gap)]:
                if key in cfg: check(val<=cfg[key],key)
            if total and 'min_session' in cfg: check(total>=cfg['min_session'],'min_session')
            if total and 'start_first' in cfg: check(bool(pos.get(1)), 'start_first')
            if 'no_gap' in cfg: check(gap==0,'no_gap')
        for key,val in [('max_sessions',sessions),('max_days',sum(v>0 for v in days.values())),('max_gap_week',gaps),('max_day',max(days.values(),default=0))]:
            if key in cfg: check(val<=cfg[key],key)
        if 'min_sessions' in cfg: check(sessions>=cfg['min_sessions'],'min_sessions')
    doubles={}; configs=defaultdict(dict)
    for r in rules['hard']:
        src=r['source']; key=r.get('rule'); o=r.get('original',{})
        if src=='fixed_lessons': check(used['assignment',o['assignment_id'],o['slot_id']]==1,'fixed lesson')
        elif src=='class_activities' or key=='Cấm tiết': pass
        elif key=='Bắt buộc dạy': check(used[r['kind'],r['target_id'],r['slot_id']]>=1,'required lesson')
        elif key in ('Tối đa tiết mỗi ngày','Tối đa tiết mỗi buổi'):
            totals=Counter()
            for sid,s in slots.items(): totals[s['day'],s['session'] if key.endswith('buổi') else '']+=used[r['kind'],r['target_id'],sid]
            check(all(n<=r['value'] for n in totals.values()),key)
        elif src in ('teacher_limits','class_limits','subject_limits'): configs[src,r['target_id']][key]=r['config']['value']
        elif src=='double_period_rules': doubles[o['subject_id']]=o['pairs']
        elif src=='reserve_rules':
            sub=o['subject_id']; cfg=r['config']
            for sid,s in slots.items():
                if not used['subject',sub,sid]: continue
                free=sum(t['subject_id']==sub and not used['teacher',t['id'],sid] and ('teacher',t['id'],sid) not in blocked and (not cfg['present'] or any(used['teacher',t['id'],x] for x in groups[s['day'],s['session']] if x!=sid)) for t in data['teachers'])
                check(free>=cfg['value'],'reserve')
        else: errors.append('unsupported rule '+src)
    for (src,t),cfg in configs.items():
        if src=='teacher_limits': limits(cfg,lambda s:used['teacher',t,s])
        elif src=='class_limits' and t in cs: limits(cfg,lambda s:int((t,s) in occupied) or used['class',t,s])
        elif src=='subject_limits':
            for cl,sub in subjects:
                if sub!=t: continue
                days=Counter()
                for (day,session),ids in groups.items():
                    n=sum(per_subject[cl,sub,s] for s in ids); days[day]+=n
                    if 'max_session' in cfg: check(n<=cfg['max_session'],'subject max_session')
                active=sorted(d for d,n in days.items() if n)
                for key,val in [('max_day',max(days.values(),default=0)),('max_days',len(active))]:
                    if key in cfg: check(val<=cfg[key],'subject '+key)
                if 'min_days' in cfg: check(len(active)>=cfg['min_days'],'subject min_days')
                if 'min_distance' in cfg: check(all(b-a>=cfg['min_distance'] for a,b in zip(active,active[1:])),'subject min_distance')
    if policy=='legacy':
        check(all(u['block_length']==1 or u['session']=='Chiều' for u in units),'legacy morning block policy')
        totals=Counter()
        for (cl,sub,day),entries in pair.items():
            e=sorted(entries); valid=len(e)==2 and e[1][0]==e[0][0]+1 and e[0][1]==e[1][1] and e[0][2]==e[1][2]=='Chính khóa'
            check(len(e)<=1 or (bool(doubles.get(sub)) and valid),'legacy pair'); totals[cl,sub]+=int(valid)
        eligible={(p['class_id'],p['subject_id']) for p in pp.values() if p['activity']=='Chính khóa' and p['session']!='Chiều' and p['plan_id'] in {a['plan_id'] for a in aa.values()}}
        for cl,sub in eligible: check(totals[cl,sub]==doubles.get(sub,0),'pair quantity')
    else: check(not any(doubles.values()),'legacy pair conversion required')
    return dict(valid=not errors,violations=dict(Counter(errors)),selected_blocks=len(placements),persisted=False)


def run(path,project,seconds=30,teacher=None,new_limit=None,policy='legacy'):
    from flexible_repository11 import connect,validate,term_snapshot
    from flexible_hard_constraints11 import inventory
    from flexible_hard_integration11 import compile_hard
    from flexible_advanced_hard11 import add_advanced,classify
    from flexible_preflight11 import changed_rules
    from solver_integration11 import build_model
    from ortools.sat.python import cp_model
    if not 0<seconds<=120: raise ValueError('Invalid time limit')
    with closing(connect(path)) as c:
        c.execute('BEGIN'); validate(c); c.row_factory=sqlite3.Row; rules=inventory(c,project); data=term_snapshot(c,rules['term_id'])
    adapted, obligations, baseline=compile_hard(data,rules)
    if (teacher is None)!=(new_limit is None): raise ValueError('Specify both trial arguments')
    if teacher is not None: rules=changed_rules(rules,teacher,new_limit)
    model,vs=build_model(adapted['counts'],adapted['candidates'])
    for ix,exact in obligations:
        n=sum(vs[i] for i in ix); model.Add(n==1 if exact else n>=1)
    add_advanced(model,vs,data,adapted,rules,pair_policy=policy)
    error=model.Validate()
    if error: raise ValueError(error)
    solver=cp_model.CpSolver(); solver.parameters.max_time_in_seconds=seconds; solver.parameters.num_search_workers=4
    status=solver.Solve(model); result=None
    if status in (cp_model.OPTIMAL,cp_model.FEASIBLE):
        result=validate_selection(data,rules,[(c.unit,c.slots) for c,v in zip(adapted['candidates'],vs) if solver.Value(v)],policy)
    return dict(status=solver.StatusName(status),wall_time=solver.WallTime(),baseline_report=baseline,validation=result,trial=teacher is not None,teacher_id=teacher,new_limit=new_limit,pair_policy=policy,unsupported_hard=len(classify(rules)[1]),selection_gate_pass=bool(result and result['valid']),compatibility_gate_pass=False,solver_ready=False,persisted=False)


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('project',type=int); p.add_argument('--seconds',type=float,default=30); p.add_argument('--teacher',type=int); p.add_argument('--new-limit',type=int); p.add_argument('--policy',choices=['legacy','flexible'],default='legacy'); a=p.parse_args()
    r=run(a.database,a.project,a.seconds,a.teacher,a.new_limit,a.policy); print(json.dumps(r,ensure_ascii=False,indent=2)); raise SystemExit(0 if r['selection_gate_pass'] else 2)
