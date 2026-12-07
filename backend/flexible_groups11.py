"""Read-only shared teaching projection; explicit replacement of shared groups."""
from flexible_repository11 import read_term
from teaching_unit_engine11 import TeachingUnit, split_shared
from timeframe_engine11 import Timeframe


def inspect_groups(path, term_id, groups=None):
    data = read_term(path, term_id)
    plans = {p['plan_id']: p for p in data['plans']}
    assignments = {a['assignment_id']: a for a in data['assignments']}
    legacy = {i for u in data['units'] if u['legacy_c123'] for i in u['assignment_ids']}
    singles = [TeachingUnit((i,), plans[a['plan_id']]['activity'], plans[a['plan_id']]['session'],
                            a['actual_periods'], a['block_length'], i in legacy)
               for i,a in assignments.items()]
    original = [dict(assignment_ids=u['assignment_ids'], actual_periods=u['actual_periods'])
                for u in data['units'] if len(u['assignment_ids']) > 1]
    proposed = original if groups is None else groups
    if not isinstance(proposed, list): raise ValueError('Expected group list')
    by_id = {u.assignment_ids[0]: u for u in singles}
    shared = []
    for g in proposed:
        if not isinstance(g, dict) or set(g) != {'assignment_ids','actual_periods'} or not isinstance(g['assignment_ids'], list):
            raise ValueError('Invalid group fields')
        ids = tuple(g['assignment_ids'])
        if len(ids)<2 or any(type(i) is not int or i not in by_id for i in ids): raise ValueError('Invalid group members')
        members = [assignments[i] for i in ids]
        ps = [plans[a['plan_id']] for a in members]
        if len({p['class_id'] for p in ps}) != len(ids) or len({p['subject_id'] for p in ps}) != 1 or len({a['teacher_id'] for a in members}) != 1 or len({a['room_id'] for a in members}) != 1:
            raise ValueError('Incompatible class, subject, teacher or room')
        u = by_id[ids[0]]
        shared.append(TeachingUnit(ids,u.activity,u.session,g['actual_periods'],u.block_length,u.legacy_c123))
    units = split_shared(singles, shared)
    frame = Timeframe(term_id,data['slots'])
    rows=[]
    for u in units:
        used=set(); capacity=0
        for b in u.candidates(frame):
            if not used.intersection(b): used.update(b); capacity+=1
        rows.append(dict(assignment_ids=u.assignment_ids, actual_periods=u.periods, block_length=u.block_length,
                         activity=u.activity,session=u.session,legacy_c123=u.legacy_c123,
                         structural_shortage=capacity<u.block_count,disjoint_capacity=capacity))
    teacher=sum(u.periods for u in units)
    total=sum(u.periods*len(u.assignment_ids) for u in units)
    if total != data['totals']['assignment_periods']: raise ValueError('Period conservation failed')
    if groups is None and teacher != data['totals']['teacher_periods']: raise ValueError('Legacy teacher totals differ')
    return dict(term_id=term_id,persisted=False,replacement_draft=groups is not None,groups=len(shared),units=rows,
                structural_shortages=sum(r['structural_shortage'] for r in rows),
                totals=dict(assignment_periods=total,teacher_periods=teacher,saved_teacher_periods=total-teacher,
                            original_teacher_periods=data['totals']['teacher_periods']))


if __name__=='__main__':
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('term',type=int); p.add_argument('--groups'); a=p.parse_args()
    print(json.dumps(inspect_groups(a.database,a.term,json.loads(Path(a.groups).read_text()) if a.groups else None),ensure_ascii=False,indent=2))
