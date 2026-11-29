"""Comparable diagnostics for manual moves, using current project settings."""
def snapshot(q):
    details=q['advanced']['details']
    cost=round(sum(r['amount']*r['weight'] for r in details if r['mode']=='soft')+q.get('position_cost',0), 4)
    criteria=q['criteria']; weights=(40,40,20)
    total=sum(w for v,w in zip(criteria,weights) if v is not None)
    score=round(sum(v*w for v,w in zip(criteria,weights) if v is not None)/total,1) if total and not q['issues'] else None
    return dict(hard=len(q['issues']),cost=cost,score=score,gaps=sum(r['gaps'] for r in q['teachers']),class_gaps=sum(r['gaps'] for r in q['classes']),sessions=sum(r['sessions'] for r in q['teachers']))

def compare(old,new,before=None):
    before=before if before is not None else snapshot(old)
    after=snapshot(new)
    def index(q):
        return {(r['group'],r['id'],r.get('class_id'),r['rule'],r['mode']):r for r in q['advanced']['details']}
    a,b=index(old),index(new); changes=[]
    for k in sorted(a.keys()|b.keys(),key=str):
        x,y=a.get(k,{}),b.get(k,{})
        v,w=x.get('amount',0),y.get('amount',0)
        if v!=w: changes.append({**(y or x),'before':v,'after':w})
    return dict(before=before,after=after,gaps=after['gaps'],class_gaps=after['class_gaps'],delta=round(after['cost']-before['cost'],4),rule_changes=changes,remaining_issues=new['issues'])
