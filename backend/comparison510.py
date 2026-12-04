"""Read-only comparison under the current project configuration."""
from collections import Counter


def scope(result):
    ids = result.get('class_ids')
    return (None if ids is None else tuple(sorted(set(ids))), result.get('session_scope') or 'both', result.get('afternoon_unit'))


def positions(result):
    return Counter(tuple(row.get(k) for k in ('assignment_id','slot_id','class_id','subject_id','teacher_id','room_id')) for row in result['rows'])


def compare(items):
    comparable = len({scope(r) for _, r, _ in items}) == 1
    base = positions(items[0][1])
    rows = []
    for meta, result, q in items:
        pos = positions(result)
        penalty = sum(d['amount']*d['weight'] for d in q['advanced']['details'] if d['mode']=='soft') + q['position_cost']
        valid = not q['issues'] and q['actual']==q['expected'] and q['fixed_ok']==q['fixed_total'] and q['expected']>0
        rows.append(dict(**meta, quality=q, valid=valid, penalty=round(penalty,6), teacher_gaps=sum(x['gaps'] for x in q['teachers']), class_gaps=sum(x['gaps'] for x in q['classes']), removed=sum((base-pos).values()), added=sum((pos-base).values())))
    for r in rows:
        r['metrics'] = metrics(r['quality'])
        r['teacher_changes'] = teacher_changes(rows[0]['quality'], r['quality']) if comparable else []
        r['valid'] = r['valid'] and not any(r['metrics'][k] for k in ('missing','extra','missing_pairs','unexpected_pairs'))
    eligible = [r for r in rows if r['valid']]
    def rank(r): return (r['penalty'],r['teacher_gaps'],r['class_gaps'])
    best = [r['id'] for r in eligible if rank(r)==min(map(rank,eligible))] if comparable and eligible else []
    return dict(comparable=comparable, recommended_ids=best, rows=rows)


def metrics(q):
    t = q.get('teacher_quality', {}).get('teachers', [])
    c = q.get('class_quality', {}).get('classes', [])
    s = q.get('subject_quality', {}).get('subjects', [])
    return dict(single=sum(x['single_sessions'] for x in t),
                overload=sum(x['overload_sessions'] or 0 for x in t),
                overload_teachers=sum(x['overload_limit'] is not None for x in t),
                missing=sum(x['missing'] for x in c), extra=sum(x['extra'] for x in c),
                missing_pairs=sum(x['missing_double_periods'] for x in s),
                unexpected_pairs=sum(x['unexpected_double_periods'] for x in s))


def teacher_changes(base, current):
    a = {x['id']: x for x in base.get('teacher_quality', {}).get('teachers', [])}
    b = {x['id']: x for x in current.get('teacher_quality', {}).get('teachers', [])}
    out = []
    for i in sorted(a.keys() & b.keys()):
        delta = {k: b[i][k]-a[i][k] for k in ('single_sessions','gaps','daily_range')}
        delta['overload_sessions'] = (b[i]['overload_sessions']-a[i]['overload_sessions']
            if a[i]['overload_sessions'] is not None and b[i]['overload_sessions'] is not None else None)
        values = [v for v in delta.values() if v is not None]
        status = ('mixed' if min(values)<0<max(values) else 'improved' if min(values)<0 else 'worse' if max(values)>0 else 'unchanged')
        out.append(dict(id=i, delta=delta, status=status))
    return out
