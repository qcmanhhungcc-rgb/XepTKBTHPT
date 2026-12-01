from collections import defaultdict,Counter
from groups954 import specs
from fastapi import HTTPException

def valid_groups(c,term,result):
    """Only complete declared C1–C3 units may share a resource."""
    try: gs=specs(c,term,result.get('session_scope','both'),None if result.get('class_ids') is None else set(result['class_ids']))
    except HTTPException: return {}
    slots={r['id']:dict(r) for r in c.execute('SELECT * FROM slots WHERE term_id=?',(term,))}
    by=defaultdict(list)
    for r in result.get('rows',[]):
        s=slots.get(r.get('slot_id'))
        if s and s['session']=='Chiều': by[r.get('unit',r['assignment_id']),s['day']].append((s,r))
    out={}; used=Counter()
    for key,rr in sorted(by.items(),key=lambda x:str(x[0])):
        for g,ids in gs:
            if used[g['id']]>=g['blocks']: continue
            if Counter((s['period'],r['assignment_id']) for s,r in rr)!=Counter((p,i) for p in (1,2,3) for i in ids): continue
            if any(r['teacher_id']!=g['teacher_id'] or r['subject_id']!=g['subject_id'] or r.get('room_id')!=g['room_id'] or s['activity']=='Không sử dụng' for s,r in rr): continue
            if any({r['class_id'] for s,r in rr if s['period']==p}!=set(g['members']) for p in (1,2,3)): continue
            used[g['id']]+=1
            for s,r in rr: out[r['assignment_id'],s['id']]=g['id']
            break
    return out

def resource_key(r,valid):
    k=(r['assignment_id'],r['slot_id'])
    return ('group',valid[k]) if k in valid else ('assignment',r['assignment_id'])
