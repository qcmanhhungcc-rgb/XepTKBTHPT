"""Descriptive detail for the current evaluation scope; no solver changes."""
from collections import Counter


def enrich(q, configs, plans, assignments, counts):
    expected, actual, missing, extra = (Counter() for _ in range(4))
    plan_actual = Counter()
    for i, a in assignments.items():
        plan_actual[a['plan_id']] += counts[i]
    for i, p in plans.items():
        cl = p['class_id']
        n, m = p['periods'], plan_actual[i]
        expected[cl] += n
        actual[cl] += m
        missing[cl] += max(0, n-m)
        extra[cl] += max(0, m-n)
    for r in q['class_quality']['classes']:
        cl = r['id']
        r.update(expected=expected[cl], actual=actual[cl], missing=missing[cl], extra=extra[cl])
    for r in q['teacher_quality']['teachers']:
        cfg = configs.get(r['id'], {}).get('avoid_overload')
        limit = cfg['value'] if cfg and cfg.get('mode') == 'soft' else None
        loads = [s['periods'] for s in r['session_load']]
        r.update(overload_limit=limit,
                 overload_sessions=sum(n>limit for n in loads) if limit is not None else None,
                 overload_periods=sum(max(0,n-limit) for n in loads) if limit is not None else None,
                 overload_scope_partial=q['scope'] is not None)
