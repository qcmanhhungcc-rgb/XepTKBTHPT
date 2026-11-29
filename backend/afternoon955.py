def actual(row):
    return row['periods'] * (3 if row['session']=='Chiều' else 1)

def expanded(row):
    r=dict(row); r['periods']=actual(row); return r


def effective(plan, assignments):
    """Single teacher is a persistent link; multiple teachers retain explicit split."""
    rows=[dict(a) for a in assignments]
    if plan['periods']<=0: return []
    if len(rows)==1: rows[0]['periods']=plan['periods']
    return rows

def effective_rows(c,term,rows):
    from collections import defaultdict
    grouped=defaultdict(list)
    for a in rows: grouped[a['plan_id']].append(a)
    return [a for p in c.execute('SELECT id,periods FROM plans WHERE term_id=?',(term,)) for a in effective(p,grouped[p['id']])]
