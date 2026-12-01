from collections import defaultdict
from double_periods import eligible

def check(c, project, slots, plans, rules, occupied, issue):
 term=project['term_id']; pid=project['id']
 slots=[s for s in slots if s['activity']!='Không sử dụng']
 names={t:{r['id']:r['name'] for r in c.execute('SELECT id,name FROM '+t)} for t in ('teachers','classes','rooms')}
 aa=list(c.execute('SELECT a.*,p.class_id,p.subject_id,p.session,p.activity,sub.name AS subject_name FROM assignments a JOIN plans p ON p.id=a.plan_id JOIN subjects sub ON sub.id=p.subject_id WHERE p.term_id=?',(term,)))
 from afternoon955 import expanded, effective_rows
 aa=[expanded(a) for a in effective_rows(c,term,aa) if a['periods']>0]
 from groups954 import specs
 from fastapi import HTTPException
 try: gs=specs(c,term)
 except HTTPException as e: issue('Lỗi',str(e.detail)); gs=[]
 shared={i for g,ids in gs for i in ids}
 shared_teachers={g['teacher_id'] for g,ids in gs}; shared_rooms={g['room_id'] for g,ids in gs if g['room_id'] is not None}
 loads={t:defaultdict(list) for t in names}
 fixed=list(c.execute('SELECT * FROM fixed_lessons WHERE project_id=?',(pid,)))
 byid={a['id']:a for a in aa}; reserved=defaultdict(set); forced=defaultdict(set)
 for f in fixed:
  a=byid.get(f['assignment_id'])
  if a:
   forced[a['id']].add(f['slot_id'])
   for t,k in [('teachers','teacher_id'),('classes','class_id'),('rooms','room_id')]:
    if a[k] is not None: reserved[t,a[k],f['slot_id']].add(a['id'])
 for a in aa:
  for t,k in [('teachers','teacher_id'),('classes','class_id'),('rooms','room_id')]:
   if a[k] is not None: loads[t][a[k]].append(a)
  if a['room_id'] is not None:
   room=c.execute('SELECT capacity FROM rooms WHERE id=?',(a['room_id'],)).fetchone(); cl=c.execute('SELECT size FROM classes WHERE id=?',(a['class_id'],)).fetchone()
   if room and cl and room[0]<cl[0]: issue('Cảnh báo',f"{names['classes'][a['class_id']]}: phòng ưu tiên {names['rooms'][a['room_id']]} không đủ sức chứa")
 def candidates(a):
  return {s['id'] for s in slots if eligible(a,s,rules,occupied) and all(not (reserved[t,a[k],s['id']]-({a['id']} | (shared if a['id'] in shared and t!='classes' else set()))) for t,k in [('teachers','teacher_id'),('classes','class_id'),('rooms','room_id')] if a[k] is not None)}
 available={a['id']:candidates(a) for a in aa}
 # Maximum bipartite matching: each required lesson needs a distinct slot per resource.
 def match(rows):
  units=[]; owner={}; locked=set(); invalid=[]
  for a in rows:
   aid=a['id']; fs=forced[aid]
   if len(fs)>a['periods']: invalid.append(aid)
   for sid in sorted(fs):
    if sid not in available[aid] or sid in owner: invalid.append(aid); continue
    owner[sid]=-1; locked.add(sid)
   units.extend([aid]*max(0,a['periods']-len(fs)))
  def visit(i,seen):
   for sid in sorted(available[units[i]]-locked):
    if sid in seen: continue
    seen.add(sid)
    if sid not in owner or visit(owner[sid],seen): owner[sid]=i;return True
   return False
  n=len(locked)+sum(visit(i,set()) for i in range(len(units)))
  matched=set(owner.values()); missing=defaultdict(int)
  for i,aid in enumerate(units):
   if i not in matched: missing[aid]+=1
  return n,sum(a['periods'] for a in rows),missing,invalid
 for t,items in loads.items():
  for target,rows in items.items():
   if (t=='teachers' and target in shared_teachers) or (t=='rooms' and target in shared_rooms):
    issue('Cảnh báo',f'{names[t][target]}: nguồn lực nhóm ghép được kiểm tra chính xác khi xếp CP-SAT'); continue
   n,total,missing,invalid=match(rows)
   if n<total or invalid:
    details=[]
    for aid,count in missing.items():
     a=byid[aid]; av=available[aid]; counts={b:sum(s['id'] in av and s['session']==b for s in slots) for b in ('Sáng','Chiều')}
     details.append(f"{names['classes'][a['class_id']]} – {a['subject_name']} – {names['teachers'][a['teacher_id']]} ({a['activity']}, {a['session']}): chưa ghép {count} tiết; ô khả dụng Sáng {counts['Sáng']}, Chiều {counts['Chiều']}")
    if invalid: details.append('Có tiết cố định không hợp lệ hoặc trùng vị trí')
    issue('Cảnh báo' if t=='rooms' else 'Lỗi',f"{names[t][target]}: bố trí tối đa {n}/{total} tiết khi kiểm tra riêng nguồn lực. "+'; '.join(details)+'. Tiết chưa ghép là một kết quả kiểm tra, không nhất thiết là nguyên nhân duy nhất.')
   table={'teachers':'teacher_rules','classes':'class_rules','rooms':'room_rules'}[t]
   limits=[r for r in rules[table] if r['target_id']==target and r['kind'] in ('Tối đa tiết mỗi ngày','Tối đa tiết mỗi buổi')]
   for r in limits:
    keys={(s['day'],s['session'] if r['kind']=='Tối đa tiết mỗi buổi' else '') for s in slots if any(s['id'] in available[a['id']] for a in rows)}
    if len(keys)*r['limit_value']<total: issue('Cảnh báo' if t=='rooms' else 'Lỗi',f"{names[t][target]}: vượt giới hạn {r['kind'].lower()}")
 for a in aa:
  if len(available[a['id']])<a['periods']: issue('Lỗi',f"{a['code']}: thiếu vị trí sau khi xét tiết cố định")
 # Check explicit afternoon blocks and teacher session bounds before solving.
 from teacher_limits import load
 for a in aa:
  if a['session']!='Chiều' or not a['periods']: continue
  if a['periods']%3: issue('Lỗi',f"{names['classes'][a['class_id']]} – {a['subject_name']} – {names['teachers'][a['teacher_id']]}: {a['periods']} tiết chiều, cần chia hết cho 3")
  days=defaultdict(set)
  for s in slots:
   if s['session']=='Chiều' and s['id'] in available[a['id']]: days[s['day']].add(s['period'])
  if 3*sum({1,2,3}<=v for v in days.values())<a['periods']: issue('Lỗi',f"{names['classes'][a['class_id']]} – {a['subject_name']}: không đủ cụm C1–C3 khả dụng")
 # Grouped classes can share teacher periods; avoid overcounting by limiting this check to ungrouped teachers.
 grouped={r[0] for r in c.execute('SELECT DISTINCT a.teacher_id FROM assignments a JOIN plans p ON p.id=a.plan_id JOIN groups g ON g.term_id=p.term_id AND g.subject_id=p.subject_id JOIN group_members gm ON gm.group_id=g.id AND gm.class_id=p.class_id WHERE p.term_id=?',(term,))}
 for tid,cfg in load(c,pid).items():
  if tid in grouped or tid in shared_teachers: continue
  rows=loads['teachers'].get(tid,[])
  if any(a['session']=='Cả hai' and a['periods'] for a in rows): continue
  lo=cfg.get('min_session',{}); hi=cfg.get('max_session',{})
  minimum=lo.get('value',1) if lo.get('mode')=='hard' else 1
  maximum=hi.get('value',10) if hi.get('mode')=='hard' else 10
  for buoi in ('Sáng','Chiều'):
   n=sum(a['periods'] for a in rows if a['session']==buoi)
   if n and (n<minimum or minimum>maximum or (buoi=='Chiều' and maximum<3)):
    issue('Lỗi',f"{names['teachers'][tid]}: {n} tiết {buoi}, không đáp ứng giới hạn {minimum}–{maximum} tiết/buổi và cụm chiều 3 tiết")
 expected={(d,s,p) for d in range(2,9) for s in ('Sáng','Chiều') for p in range(1,6)}
 actual={(r['day'],r['session'],r['period']) for r in c.execute('SELECT * FROM slots WHERE term_id=?',(term,))}
 if expected-actual: issue('Cảnh báo',f'Khung thời gian thiếu {len(expected-actual)} vị trí trong mẫu 70 ô')
