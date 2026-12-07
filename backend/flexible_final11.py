"""Coordinated read-only drafts on one validated V2 snapshot."""
from collections import Counter
from flexible_repository11 import read_term
from teaching_unit_engine11 import TeachingUnit, split_shared
from timeframe_engine11 import Timeframe


def compile_draft(data, plan_edits=(), assignment_edits=(), groups=None):
    plans = {p['plan_id']: dict(p) for p in data['plans']}
    assignments = {a['assignment_id']: dict(a) for a in data['assignments']}
    original = {i: dict(p) for i,p in plans.items()}
    legacy = {i for u in data['units'] if u['legacy_c123'] for i in u['assignment_ids']}
    def apply(rows, edits, key, fields):
        seen = set()
        for e in edits:
            if not isinstance(e, dict) or set(e)-({key}|fields): raise ValueError('Invalid draft fields')
            i=e.get(key)
            if type(i) is not int or i not in rows or i in seen: raise ValueError('Invalid draft ID')
            seen.add(i); rows[i].update(e)
    apply(plans,plan_edits,'plan_id',{'actual_periods','block_length','activity','session'})
    apply(assignments,assignment_edits,'assignment_id',{'actual_periods','block_length'})
    frame=Timeframe(data['term_id'],data['slots'])
    errors=[]; counts=Counter(); singles={}
    for i,a in assignments.items():
        p=plans[a['plan_id']]
        keep=i in legacy and p['session']=='Chiều' and a['block_length']==3 and p['activity']==original[a['plan_id']]['activity']
        singles[i]=TeachingUnit((i,),p['activity'],p['session'],a['actual_periods'],a['block_length'],keep)
        counts[a['plan_id']]+=a['actual_periods']
        if a['block_length']!=p['block_length']: errors.append(f'Assignment {i}: block mismatch')
    for i,p in plans.items():
        TeachingUnit((i,),p['activity'],p['session'],p['actual_periods'],p['block_length'])
        if counts[i]!=p['actual_periods']: errors.append(f'Plan {i}: period mismatch')
    if groups is None:
        groups=[dict(assignment_ids=u['assignment_ids'],actual_periods=u['actual_periods']) for u in data['units'] if len(u['assignment_ids'])>1]
    shared=[]
    for g in groups:
        if not isinstance(g,dict) or set(g)!={'assignment_ids','actual_periods'} or not isinstance(g['assignment_ids'],list): raise ValueError('Invalid group fields')
        ids=tuple(g['assignment_ids'])
        if len(ids)<2 or any(type(i) is not int or i not in singles for i in ids): raise ValueError('Invalid group members')
        aa=[assignments[i] for i in ids]; pp=[plans[a['plan_id']] for a in aa]
        if len({p['class_id'] for p in pp})!=len(ids) or len({p['subject_id'] for p in pp})!=1 or len({a['teacher_id'] for a in aa})!=1 or len({a['room_id'] for a in aa})!=1: raise ValueError('Incompatible group resources')
        u=singles[ids[0]]; shared.append(TeachingUnit(ids,u.activity,u.session,g['actual_periods'],u.block_length,u.legacy_c123))
    units=split_shared(singles.values(),shared); shortages=[]; rows=[]
    for u in units:
        used=set(); capacity=0
        for b in u.candidates(frame):
            if not used.intersection(b): used.update(b); capacity+=1
        row=dict(assignment_ids=u.assignment_ids,actual_periods=u.periods,block_length=u.block_length,activity=u.activity,session=u.session,legacy_c123=u.legacy_c123,capacity=capacity)
        rows.append(row)
        if capacity<u.block_count: shortages.append(row)
    total=sum(a['actual_periods'] for a in assignments.values()); teacher=sum(u.periods for u in units)
    if sum(u.periods*len(u.assignment_ids) for u in units)!=total: raise ValueError('Conservation failed')
    return dict(term_id=data['term_id'],persisted=False,ready=not errors and not shortages,errors=errors,structural_shortages=shortages,units=rows,totals=dict(plan_periods=sum(p['actual_periods'] for p in plans.values()),assignment_periods=total,teacher_periods=teacher,saved_teacher_periods=total-teacher))


def inspect_final(path,term_id,plan_edits=(),assignment_edits=(),groups=None):
    return compile_draft(read_term(path,term_id),plan_edits,assignment_edits,groups)


if __name__=='__main__':
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('term',type=int); p.add_argument('--draft'); a=p.parse_args()
    d=json.loads(Path(a.draft).read_text()) if a.draft else {}
    if not isinstance(d,dict) or set(d)-{'plan_edits','assignment_edits','groups'}: p.error('Invalid draft fields')
    r=inspect_final(a.database,a.term,**d); print(json.dumps(r,ensure_ascii=False,indent=2)); raise SystemExit(0 if r['ready'] else 1)
