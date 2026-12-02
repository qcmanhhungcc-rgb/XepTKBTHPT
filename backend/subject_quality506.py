"""Read-only subject distribution metrics; morning pairs and afternoon blocks differ."""
from collections import defaultdict
from teacher_quality504 import describe


def report(subjects, assignments, double, details, result):
    scope = result.get('session_scope')
    session = {'morning': 'Sáng', 'afternoon': 'Chiều'}.get(scope)
    groups = defaultdict(dict)
    required = set()
    for a in assignments.values():
        key = a['class_id'], a['subject_id']
        groups[key]
        if a['activity'] == 'Chính khóa' and a['session'] != 'Chiều' and session != 'Chiều':
            required.add(key)
    for (cl, sub, day, shift), entries in subjects.items():
        if not session or shift == session:
            groups[cl, sub][day, shift] = set(entries)
    rows = []
    for (cl, sub), sessions in sorted(groups.items()):
        row = dict(class_id=cl, subject_id=sub, **describe({k: {e[0] for e in es} for k, es in sessions.items()}))
        pairs = invalid = blocks = invalid_blocks = 0
        for (_, shift), entries in sessions.items():
            e = sorted(entries)
            if shift == 'Chiều':
                if result.get('afternoon_unit') == 'block3':
                    valid = [v[0] for v in e] == [1, 2, 3] and len({v[1] for v in e}) == 1
                    blocks += int(valid)
                    invalid_blocks += int(not valid)
                continue
            if len(e) == 2 and e[1][0] == e[0][0] + 1 and e[0][1] == e[1][1] and e[0][2] == e[1][2] == 'Chính khóa':
                pairs += 1
            elif len(e) > 1:
                invalid += 1
        target = double.get(sub, 0) if (cl, sub) in required else 0
        relevant = [d for d in details if d['group'] == 'subject' and d['id'] == sub and d.get('class_id') == cl]
        row.update(double_periods=pairs, required_double_periods=target,
                   missing_double_periods=max(0, target-pairs), unexpected_double_periods=max(0, pairs-target),
                   invalid_morning_sessions=invalid, afternoon_blocks=blocks, invalid_afternoon_blocks=invalid_blocks,
                   advanced_soft_penalty=round(sum(d['amount']*d['weight'] for d in relevant if d['mode']=='soft'), 6),
                   advanced_hard_violation_units=sum(d['amount'] for d in relevant if d['mode']=='hard'))
        rows.append(row)
    totals = {k: sum(r[k] for r in rows) for k in ('double_periods', 'required_double_periods', 'missing_double_periods', 'unexpected_double_periods', 'invalid_morning_sessions', 'afternoon_blocks', 'invalid_afternoon_blocks')}
    return dict(subjects=rows, partial=result.get('class_ids') is not None or session is not None, session_scope=scope, **totals)
