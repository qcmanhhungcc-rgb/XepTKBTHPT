"""Read-only coordinated plan/assignment drafts; shared units remain unchanged."""
from flexible_repository11 import read_term
from teaching_unit_engine11 import TeachingUnit
from timeframe_engine11 import Timeframe


def inspect_assignments(path, term_id, edits=(), plan_edits=()):
    data = read_term(path, term_id)
    frame = Timeframe(term_id, data['slots'])
    plans = {p['plan_id']: dict(p) for p in data['plans']}
    original_plans = {i: dict(p) for i,p in plans.items()}
    assignments = {a['assignment_id']: dict(a) for a in data['assignments']}
    original = {i: dict(a) for i,a in assignments.items()}
    def apply(rows, changes, key, fields):
        seen = set()
        for e in changes:
            if not isinstance(e, dict) or set(e) - (fields | {key}):
                raise ValueError('Invalid draft fields')
            i = e.get(key)
            if type(i) is not int or i not in rows or i in seen:
                raise ValueError('Unknown or duplicate draft ID')
            seen.add(i); rows[i].update(e)
    apply(plans, plan_edits, 'plan_id', {'actual_periods','block_length','activity','session'})
    apply(assignments, edits, 'assignment_id', {'actual_periods','block_length'})
    shared = {i for u in data['units'] if len(u['assignment_ids']) > 1 for i in u['assignment_ids']}
    legacy_ids = {i for u in data['units'] if u['legacy_c123'] for i in u['assignment_ids']}
    totals = {i: 0 for i in plans}
    rows = []
    for i,a in assignments.items():
        p = plans[a['plan_id']]; changed = a != original[i] or p != original_plans[a['plan_id']]
        legacy = (i in legacy_ids and p['session'] == 'Chiều' and a['block_length'] == 3
                  and p['activity'] == original_plans[a['plan_id']]['activity'])
        u = TeachingUnit((i,), p['activity'], p['session'], a['actual_periods'], a['block_length'], legacy)
        blocks = u.candidates(frame); used = set(); capacity = 0
        for b in blocks:
            if not used.intersection(b): used.update(b); capacity += 1
        totals[a['plan_id']] += u.periods
        rows.append(dict(a, class_id=p['class_id'], subject_id=p['subject_id'], activity=u.activity,
                         session=u.session, legacy_c123=legacy, changed=changed,
                         required_blocks=u.block_count, disjoint_capacity=capacity,
                         structural_shortage=capacity < u.block_count,
                         block_mismatch=u.block_length != p['block_length'],
                         shared_review=i in shared and changed))
    checks = []
    for i,p in plans.items():
        TeachingUnit((i,),p['activity'],p['session'],p['actual_periods'],p['block_length'])
        delta = p['actual_periods'] - totals[i]
        checks.append(dict(plan_id=i, actual_periods=p['actual_periods'], assigned_periods=totals[i],
                           missing_periods=max(0,delta), excess_periods=max(0,-delta)))
    changed = sum(r['changed'] for r in rows)
    missing = sum(p['missing_periods'] for p in checks); excess = sum(p['excess_periods'] for p in checks)
    shortage = sum(r['structural_shortage'] for r in rows); mismatch = sum(r['block_mismatch'] for r in rows)
    review = sum(r['shared_review'] for r in rows)
    return dict(term_id=term_id, persisted=False, assignments=rows, plans=checks,
                changed_assignments=changed, structural_shortages=shortage, block_mismatches=mismatch,
                shared_reviews=review, draft_consistent=not any((missing,excess,shortage,mismatch,review)),
                totals=dict(plan_periods=sum(p['actual_periods'] for p in checks),
                            assignment_periods=sum(totals.values()), missing_periods=missing, excess_periods=excess,
                            original_teacher_periods=data['totals']['teacher_periods']))


if __name__ == '__main__':
    import argparse, json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); p.add_argument('term',type=int)
    p.add_argument('--draft'); p.add_argument('--plan-draft'); a=p.parse_args()
    def load(path):
        rows=json.loads(Path(path).read_text(encoding='utf-8')) if path else []
        if not isinstance(rows,list): raise ValueError('Draft must be a JSON list')
        return rows
    print(json.dumps(inspect_assignments(a.database,a.term,load(a.draft),load(a.plan_draft)),ensure_ascii=False,indent=2))
