"""Descriptive teacher workload metrics, independent of CP-SAT."""
from collections import Counter
from teacher_objective100 import daily_balance, daily_range


def describe(sessions):
    sessions = {key: set(periods) for key, periods in sessions.items() if periods}
    days = Counter()
    day_sessions = Counter()
    gaps = []
    longest = 0
    for (day, session), periods in sessions.items():
        days[day] += len(periods)
        day_sessions[day] += 1
        gaps.append(max(periods) - min(periods) + 1 - len(periods))
        run = 0
        previous = None
        for period in sorted(periods):
            run = run + 1 if previous is not None and period == previous + 1 else 1
            longest = max(longest, run)
            previous = period
    return dict(periods=sum(days.values()), days=len(days), sessions=len(sessions),
                single_sessions=sum(len(p)==1 for p in sessions.values()),
                gaps=sum(gaps), max_gap_session=max(gaps, default=0),
                max_consecutive=longest, max_daily_load=max(days.values(), default=0),
                max_session_load=max(map(len, sessions.values()), default=0),
                dual_session_days=sum(n > 1 for n in day_sessions.values()),
                daily_load=dict(sorted(days.items())),
                session_load=[dict(day=d, session=b, periods=len(p), gaps=max(p)-min(p)+1-len(p)) for (d,b),p in sorted(sessions.items())],
                daily_variance=round(sum((n-sum(days.values())/len(days))**2 for n in days.values())/len(days), 6) if days else None,
                daily_range=daily_range(days.values()), daily_balance=daily_balance(days.values()),
                sessions_over_four=sum(len(p)>4 for p in sessions.values()))


def report(groups, details, partial=False, session_scope=None):
    rows = []
    for teacher_id, sessions in groups.items():
        row = dict(id=teacher_id, **describe(sessions))
        relevant = [d for d in details if d['group'] == 'teacher' and d['id'] == teacher_id]
        row['advanced_soft_penalty'] = round(sum(d['amount'] * d['weight'] for d in relevant if d['mode'] == 'soft'), 6)
        row['advanced_hard_violation_units'] = sum(d['amount'] for d in relevant if d['mode'] == 'hard')
        rows.append(row)
    rows.sort(key=lambda r: (-r['gaps'], r['id']))
    active = [r for r in rows if r['periods']]
    rates = [r['gaps'] / r['periods'] for r in active]
    return dict(teachers=rows, partial=partial or session_scope in ('morning', 'afternoon'),
                session_scope=session_scope, active_teachers=len(active),
                total_single_sessions=sum(r['single_sessions'] for r in rows),
                total_gaps=sum(r['gaps'] for r in rows),
                teachers_with_gaps=sum(r['gaps'] > 0 for r in rows),
                max_gaps=max((r['gaps'] for r in rows), default=0),
                gap_rate_range=round(max(rates)-min(rates), 6) if rates else None)
