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
    eligible = [r for r in rows if r['valid']]
    def rank(r): return (r['penalty'],r['teacher_gaps'],r['class_gaps'])
    best = [r['id'] for r in eligible if rank(r)==min(map(rank,eligible))] if comparable and eligible else []
    return dict(comparable=comparable, recommended_ids=best, rows=rows)
