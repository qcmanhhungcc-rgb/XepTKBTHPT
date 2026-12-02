"""Descriptive class metrics; teaching and fixed activities are distinct."""
from collections import defaultdict
from teacher_quality504 import describe


def report(groups, subjects, details, occupied, slots, partial=False, session_scope=None):
    activities = defaultdict(lambda: defaultdict(set))
    session = {'morning': 'Sáng', 'afternoon': 'Chiều'}.get(session_scope)
    for cl, sid in occupied:
        slot = slots.get(sid)
        if cl in groups and slot and (not session or slot['session'] == session):
            activities[cl][slot['day'], slot['session']].add(slot['period'])
    distribution = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
    for (cl, sub, day, session_name), entries in subjects.items():
        distribution[cl][sub][day, session_name].update(e[0] for e in entries)
    rows = []
    for cl, teaching in groups.items():
        fixed = activities[cl]
        combined = {k: set(teaching.get(k, ())) | set(fixed.get(k, ()))
                    for k in teaching.keys() | fixed.keys()}
        row = dict(id=cl, **describe(combined))
        row['teaching_periods'] = describe(teaching)['periods']
        row['activity_periods'] = describe(fixed)['periods']
        row['activity_overlap_periods'] = row['teaching_periods'] + row['activity_periods'] - row['periods']
        row['subject_distribution'] = [dict(subject_id=sub, **describe(ss))
                                       for sub, ss in sorted(distribution[cl].items())]
        relevant = [d for d in details if d['group'] == 'class' and d['id'] == cl]
        row['advanced_soft_penalty'] = round(sum(d['amount'] * d['weight'] for d in relevant if d['mode'] == 'soft'), 6)
        row['advanced_hard_violation_units'] = sum(d['amount'] for d in relevant if d['mode'] == 'hard')
        rows.append(row)
    rows.sort(key=lambda r: (-r['gaps'], r['id']))
    active = [r for r in rows if r['periods']]
    rates = [r['gaps'] / r['periods'] for r in active]
    return dict(classes=rows, partial=partial or session_scope in ('morning', 'afternoon'),
                session_scope=session_scope, active_classes=len(active),
                total_gaps=sum(r['gaps'] for r in rows),
                classes_with_gaps=sum(r['gaps'] > 0 for r in rows),
                max_gaps=max((r['gaps'] for r in rows), default=0),
                gap_rate_range=round(max(rates)-min(rates), 6) if rates else None)
