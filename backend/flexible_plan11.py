"""Read-only plan drafts in actual periods; never persist or alter assignments."""
from flexible_repository11 import read_term
from timeframe_engine11 import Timeframe
from teaching_unit_engine11 import TeachingUnit


def inspect_plan(path, term_id, edits=()):
    data = read_term(path, term_id)
    frame = Timeframe(term_id, data['slots'])
    originals = {p['plan_id']: p for p in data['plans']}
    plans = {pid: dict(p) for pid,p in originals.items()}
    seen = set()
    for edit in edits:
        if not isinstance(edit, dict) or set(edit) - {'plan_id','actual_periods','block_length','session','activity'}:
            raise ValueError('Invalid draft fields')
        pid = edit.get('plan_id')
        if type(pid) is not int or pid not in plans or pid in seen:
            raise ValueError('Unknown or duplicate plan')
        seen.add(pid)
        plans[pid].update(edit)
    assigned = {pid: 0 for pid in plans}
    for a in data['assignments']:
        assigned[a['plan_id']] += a['actual_periods']
    rows = []
    for pid,p in plans.items():
        # Legacy afternoon policy stays in force for unchanged plans only.
        original = originals[pid]
        changed = p != original
        legacy = not changed and p['session']=='Chiều' and p['block_length']==3
        u = TeachingUnit((pid,),p['activity'],p['session'],p['actual_periods'],p['block_length'],legacy)
        blocks = u.candidates(frame)
        used = set(); capacity = 0
        for b in blocks:
            if not used.intersection(b):
                used.update(b); capacity += 1
        delta = u.periods - assigned[pid]
        rows.append(dict(p, changed=changed, legacy_c123=legacy, assigned_periods=assigned[pid],
                         missing_periods=max(0,delta), excess_periods=max(0,-delta),
                         required_blocks=u.block_count, disjoint_capacity=capacity,
                         structural_shortage=capacity<u.block_count,
                         requires_assignment_review=changed))
    return dict(term_id=term_id, persisted=False, plans=rows,
                totals=dict(plan_periods=sum(p['actual_periods'] for p in rows),
                            assignment_periods=sum(assigned.values()),
                            missing_periods=sum(p['missing_periods'] for p in rows),
                            excess_periods=sum(p['excess_periods'] for p in rows)),
                structural_shortages=sum(p['structural_shortage'] for p in rows),
                changed_plans=sum(p['changed'] for p in rows))


if __name__=='__main__':
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('database'); p.add_argument('term',type=int); p.add_argument('--draft')
    a=p.parse_args()
    edits=json.loads(Path(a.draft).read_text(encoding='utf-8')) if a.draft else []
    if not isinstance(edits,list): raise ValueError('Draft must be a JSON list')
    print(json.dumps(inspect_plan(a.database,a.term,edits),ensure_ascii=False,indent=2))
