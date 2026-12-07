from fastapi import HTTPException
from collections import Counter, defaultdict

def validate(c,pid,result):
    term=c.execute('SELECT term_id FROM projects WHERE id=?',(pid,)).fetchone()[0]
    slots={r['id']:r for r in c.execute('SELECT * FROM slots WHERE term_id=?',(term,))}
    scope=result.get('class_ids')
    aa={r['id']:r for r in c.execute('SELECT a.*,p.class_id,p.subject_id,p.session,p.activity FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE p.term_id=?',(term,)) if scope is None or r['class_id'] in scope}
    session={'morning':'Sáng','afternoon':'Chiều'}.get(result.get('session_scope'))
    if session: aa={i:a for i,a in aa.items() if a['session'] in (session,'Cả hai')}
    from afternoon955 import effective_rows
    aa={a['id']:a for a in effective_rows(c,term,aa.values()) if a['periods']>0}
    if result.get('afternoon_unit')=='block3':
        from afternoon955 import expanded
        aa={i:expanded(a) for i,a in aa.items()}
    keys={'class_rules':'class_id','teacher_rules':'teacher_id','subject_rules':'subject_id','room_rules':'room_id'}
    blocked={t:{(r['target_id'],r['slot_id']) for r in c.execute('SELECT * FROM '+t+' WHERE project_id=? AND kind=?',(pid,'Cấm tiết'))} for t in keys}
    occupied={(r['class_id'],r['slot_id']) for r in c.execute('SELECT * FROM class_activities WHERE project_id=?',(pid,))}
    names={t:{r["id"]:r["name"] for r in c.execute("SELECT id,name FROM "+t)} for t in ("classes","subjects","teachers","rooms") if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(t,)).fetchone()}
    seen=set(); counts=Counter(); errors=[]
    for row in result['rows']:
        i,sid=row['assignment_id'],row['slot_id']; a=aa.get(i); s=slots.get(sid)
        if a is None or s is None: errors.append(f'Phân công/vị trí không hợp lệ: {i}/{sid}'); continue
        if (i,sid) in seen: errors.append(f'Trùng tiết {i}/{sid}')
        seen.add((i,sid)); counts[i]+=1
        label=f"Lớp {names.get('classes',{}).get(a['class_id'],a['class_id'])}, {names.get('subjects',{}).get(a['subject_id'],a['subject_id'])}, GV {names.get('teachers',{}).get(a['teacher_id'],a['teacher_id'])}, {s['name']}, phân công {i}"
        if any(row.get(k)!=a[k] for k in keys.values()): errors.append(label+': sai phân công')
        if s['activity']=='Không sử dụng' or a['session'] not in ('Cả hai',s['session']) or (s['activity'] and s['activity'] not in ('Linh hoạt',a['activity'])) or (a['class_id'],sid) in occupied: errors.append(label+': vị trí không phù hợp')
        for t,k in keys.items():
            if (a[k],sid) in blocked[t]: errors.append(label+f': vi phạm Cấm tiết ({t}, ID {a[k]})')
    if result.get("afternoon_unit")=="block3":
        blocks=defaultdict(list)
        for i,sid in seen:
            s=slots[sid]; a=aa[i]
            if s["session"]=="Chiều": blocks[a["class_id"],s["day"]].append((s["period"],i))
        for key,entries in blocks.items():
            if sorted(n for n,i in entries)!=[1,2,3] or len({i for n,i in entries})!=1: errors.append(f"Cụm chiều không hợp lệ: {key}")
    for i,a in aa.items():
        if counts[i]!=a['periods']: errors.append(f"Phân công {i}: thiếu/thừa tiết (đã xếp {counts[i]}/{a['periods']})")
    for f in c.execute('SELECT * FROM fixed_lessons WHERE project_id=?',(pid,)):
        if (scope is not None or session) and f['assignment_id'] not in aa: continue
        if session and slots.get(f['slot_id']) and slots[f['slot_id']]['session']!=session: continue
        if (f['assignment_id'],f['slot_id']) not in seen: errors.append(f'Thiếu tiết cố định ID {f["id"]}')
    from groups954 import issues
    errors.extend(issues(c,term,result))
    if errors: raise HTTPException(422,'Không lưu TKB: '+ '; '.join(errors[:20]))
