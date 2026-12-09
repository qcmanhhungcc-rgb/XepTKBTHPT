"""Recompute soft scores from selected placements, without CP-SAT expressions."""
from collections import Counter, defaultdict
from itertools import combinations
from teacher_objective100 import daily_balance


def score(data, rules, selected, term):
    slots = {s['id']: s for s in data['slots']}
    groups = defaultdict(dict)
    for sid,s in slots.items():
        groups[s['day'],s['session']][s['period']] = sid
    aa = {a['assignment_id']:a for a in data['assignments']}
    pp = {p['plan_id']:p for p in data['plans']}
    used = Counter()
    for c in selected:
        keys = set()
        for aid in data['units'][c.unit]['assignment_ids']:
            a=aa[aid]; p=pp[a['plan_id']]
            keys.update([('teacher',a['teacher_id']),('class',p['class_id']),('subject',p['subject_id']),('class_subject',(p['class_id'],p['subject_id']))])
            if a.get('room_id') is not None: keys.add(('room',a['room_id']))
        for kind,target in keys:
            for sid in c.slots: used[kind,target,sid]+=1
    src,t,k=term['source'],term['target_id'],term['rule']
    lim=term.get('config',{}).get('value')
    if src.endswith('_rules') and src!='reserve_rules':
        return used[src[:-6],t,term['slot_id']]
    if src=='reserve_rules':
        blocked=set(map(tuple,rules['blocked'])); total=0
        for sid,s in slots.items():
            if not used['subject',t,sid]: continue
            free=sum(a['subject_id']==t and not used['teacher',a['id'],sid] and ('teacher',a['id'],sid) not in blocked and (not term['config']['present'] or any(oid!=sid and used['teacher',a['id'],oid] for oid in groups[s['day'],s['session']].values())) for a in data['teachers'])
            total+=max(0,lim-free)
        return total
    kind=src[:-7]; target=t
    if kind=='subject': kind='class_subject'; target=(term['class_id'],t)
    occupied=set(map(tuple,rules['occupied']))
    seq=[]; days=Counter(); day_sessions=Counter(); early=late=starts=0; gaps=[]
    for (day,session),pos in sorted(groups.items()):
        vs=[int((t,pos.get(n)) in occupied) or used[kind,target,pos.get(n)] if kind=='class' else used[kind,target,pos.get(n)] for n in range(min(pos),max(pos)+1)]
        n=sum(vs); seq.append(vs); days[day]+=n; day_sessions[day]+=bool(n)
        active=[j for j,v in enumerate(vs) if v]
        gaps.append(sum(not v for v in vs[active[0]:active[-1]+1]) if active else 0)
        starts+=bool(n) and not (min(pos)==1 and vs[0])
        early+=sum((j+(min(pos)-1 if kind=='class_subject' else 0))*v for j,v in enumerate(vs))
        late+=sum((len(vs)-1-j)*v for j,v in enumerate(vs))
    loads=list(map(sum,seq)); active_days=[d for d,n in days.items() if n]; sessions=sum(bool(n) for n in loads)
    excess=lambda xs:sum(max(0,x-lim) for x in xs)
    if k in ('compact','no_gap'): return sum(gaps)
    if k=='compact_week': return sessions
    if k=='start_first': return starts
    if k in ('early','early_finish'): return early
    if k=='late': return late
    if k=='spread':
        if kind=='teacher': return daily_balance(list(days.values()))
        if kind=='class': return sum(abs(a-b) for a,b in combinations([n for n in days.values() if n],2))
        return sum(3-(b-a) for a,b in combinations(sorted(active_days),2) if b-a<3)-3*len(active_days)
    if k=='min_distance': return sum(lim-(b-a) for a,b in combinations(sorted(active_days),2) if b-a<lim)
    if k=='avoid_both': return sum(max(0,n-1) for n in day_sessions.values())
    if k=='avoid_single': return loads.count(1)
    if k in ('max_session','avoid_overload'): return excess(loads)
    if k=='min_session': return sum(max(0,lim-n) for n in loads if n)
    if k=='max_run': return sum(max(0,sum(v[j:j+lim+1])-lim) for v in seq for j in range(len(v)-lim))
    if k=='max_gap_session': return excess(gaps)
    if k=='max_gap_week': return excess([sum(gaps)])
    if k=='max_sessions': return excess([sessions])
    if k=='min_sessions': return max(0,lim-sessions)
    if k=='max_days': return excess([len(active_days)])
    if k=='min_days': return max(0,lim-len(active_days))
    if k=='max_day': return excess(days.values())
    raise ValueError('Unsupported independent score: '+src+'/'+k)
