"""Legacy reserve and pair semantics; explicit flexible block policy."""
from collections import defaultdict


def member_index(data):
    aa = {a['assignment_id']: a for a in data['assignments']}
    pp = {p['plan_id']: p for p in data['plans']}
    return [[pp[aa[a]['plan_id']] for a in u['assignment_ids']] for u in data['units']]


def pair_edges(entries):
    index = defaultdict(list)
    for period, unit, activity, var in entries:
        if activity == 'Chính khóa': index[unit, period].append(var)
    return [(v, w) for (u, n), vs in index.items() for v in vs for w in index.get((u, n+1), ())]


def add_pairs(model, variables, data, candidates, doubles, policy):
    if policy not in ('legacy', 'flexible'): raise ValueError('Unknown pair policy')
    if policy == 'flexible':
        if any(doubles.values()): raise ValueError('Legacy double rules require explicit conversion for flexible policy')
        return
    if any(u['block_length'] != 1 and u['session'] != 'Chiều' for u in data['units']):
        raise ValueError('Flexible morning blocks require explicit flexible policy')
    slots = {s['id']: s for s in data['slots']}
    buckets = defaultdict(list); pairs = defaultdict(list)
    eligible = {(p['class_id'], p['subject_id']) for p in data['plans'] if p['activity']=='Chính khóa' and p['session']!='Chiều' and p['plan_id'] in {a['plan_id'] for a in data['assignments']}}
    index=member_index(data)
    for c,v in zip(candidates,variables):
        for p in index[c.unit]:
            for sid in c.slots:
                s=slots[sid]
                if s['session']=='Sáng': buckets[p['class_id'],p['subject_id'],s['day']].append((s['period'],c.unit,p['activity'],v))
    for (cl,sub,day), entries in buckets.items():
        total=sum(e[3] for e in entries)
        if not doubles.get(sub): model.Add(total<=1); continue
        ps=[]
        for v,w in pair_edges(entries):
            b=model.NewBoolVar('legacy_pair'); model.Add(b<=v); model.Add(b<=w); model.Add(b>=v+w-1); ps.append(b)
        model.Add(total<=2); model.Add(total<=1+sum(ps)); pairs[cl,sub].extend(ps)
    for key in eligible: model.Add(sum(pairs[key])==doubles.get(key[1],0))


def add_reserve(model, variables, data, candidates, rules):
    if not any(r['source']=='reserve_rules' for r in rules['hard']): return
    if 'teachers' not in data: raise ValueError('Reserve requires teacher catalog')
    slots={s['id']:s for s in data['slots']}; busy=defaultdict(list); lessons=defaultdict(list)
    blocked={tuple(b) for b in rules.get('blocked',())}
    index=member_index(data)
    for c,v in zip(candidates,variables):
        for k,t,s in c.resources:
            if k=='teacher': busy[t,s].append(v)
        for sub in {p['subject_id'] for p in index[c.unit]}:
            for sid in c.slots: lessons[sub,sid].append(v)
    for r in rules['hard']:
        if r['source']!='reserve_rules': continue
        sub=r['original']['subject_id']; cfg=r['config']
        for (subject,sid),vs in lessons.items():
            if subject!=sub: continue
            active=model.NewBoolVar('reserve_active'); model.AddMaxEquality(active,vs)
            available=[]; s=slots[sid]
            for t in data['teachers']:
                tid=t['id']
                if t['subject_id']!=sub or ('teacher',tid,sid) in blocked: continue
                b=sum(busy[tid,sid])
                if not cfg['present']: available.append(1-b); continue
                other=[v for oid,o in slots.items() if oid!=sid and (o['day'],o['session'])==(s['day'],s['session']) for v in busy[tid,oid]]
                if not other: continue
                present=model.NewBoolVar('reserve_present'); model.AddMaxEquality(present,other)
                free=model.NewBoolVar('reserve_free'); model.Add(free<=present); model.Add(free<=1-b); model.Add(free>=present-b); available.append(free)
            model.Add(sum(available)>=cfg['value']*active)
