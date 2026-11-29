"""Shared afternoon units; assignment totals remain in class periods."""
from collections import Counter, defaultdict
from fastapi import HTTPException
from groups953 import rows, validate

def specs(c,term,scope='both',selected=None):
    out=[]
    if scope=='morning': return out
    for g in rows(c,term):
        members=set(g['members'])
        if selected is not None and not members.intersection(selected): continue
        if selected is not None and not members.issubset(selected): raise HTTPException(422,'Cần chọn đủ lớp trong nhóm: '+g['name'])
        errors=validate(c,g,g['id'])
        ids=[]
        for cl in g['members']:
            aa=list(c.execute("SELECT a.id,a.room_id FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE p.term_id=? AND p.class_id=? AND p.subject_id=? AND p.activity=? AND p.session='Chiều' AND a.teacher_id=? AND a.periods>0",(term,cl,g['subject_id'],g['activity'],g['teacher_id'])))
            if len(aa)!=1: errors.append('Phân công nhóm không duy nhất: lớp ID '+str(cl)); continue
            if aa[0]['room_id']!=g['room_id']: errors.append('Cần thống nhất phòng nhóm và phân công lớp ID '+str(cl))
            ids.append(aa[0]['id'])
        if errors: raise HTTPException(422,g['name']+': '+'; '.join(errors))
        out.append((g,ids))
    return out

def split(aa,groups):
    units=[]; counts=[]; used=Counter()
    for g,ids in groups:
        n=3*g['blocks']
        for i in ids:
            if i not in aa: raise HTTPException(422,'Thiếu phân công nhóm '+g['name'])
            used[i]+=n
            if used[i]>aa[i]['periods']: raise HTTPException(422,'Vượt phân công nhóm '+g['name'])
        units.append(ids); counts.append(n)
    return units,counts,used

def issues(c,term,result):
    try: gs=specs(c,term,result.get('session_scope','both'),None if result.get('class_ids') is None else set(result['class_ids']))
    except HTTPException as e: return [str(e.detail)]
    if not gs: return []
    slots={r['id']:r for r in c.execute('SELECT * FROM slots WHERE term_id=?',(term,))}
    by=defaultdict(set)
    for r in result['rows']:
        s=slots.get(r['slot_id'])
        if s and s['session']=='Chiều': by[r.get('unit',r['assignment_id']),s['day'],s['period']].add(r['assignment_id'])
    expected=Counter(); actual=Counter(); errors=[]
    for g,ids in gs: expected[frozenset(ids)]+=g['blocks']
    for u,d in {(u,d) for u,d,p in by}:
        sets=[by[u,d,p] for p in (1,2,3)]
        if any(len(s)>1 for s in sets):
            if not sets[0]==sets[1]==sets[2] or frozenset(sets[0]) not in expected: errors.append('Cụm ghép chiều không hợp lệ')
            else: actual[frozenset(sets[0])]+=1
    for ids,n in expected.items():
        if actual[ids]!=n: errors.append(f'Nhóm ghép {sorted(ids)}: {actual[ids]}/{n} buổi')
    return errors
