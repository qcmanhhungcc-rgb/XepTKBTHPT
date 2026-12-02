import json, uuid, datetime, copy
from collections import defaultdict
from fastapi import HTTPException
from quality67 import evaluate
from move_quality import compare, snapshot
from swap508 import impact, rank, new_issues

def key(r): return (r['assignment_id'],r['slot_id'])

def validate(c,pid,result,baseline=None):
 q=evaluate(c,pid,result)
 issues=list(q['issues'])
 # A merged teaching unit must retain identical slot sets for every member.
 units=defaultdict(lambda:defaultdict(set))
 for r in result['rows']: units[r.get('unit',r['assignment_id'])][r['assignment_id']].add(r['slot_id'])
 for u, members in units.items():
  if len({frozenset(s) for s in members.values()})>1: issues.append(f'Nhóm ghép {u} không đồng thời')
 if baseline is not None:
  from collections import Counter
  issues=list((Counter(issues)-Counter(baseline)).elements())
  issues=[i for i in issues if not (i.startswith(('Kế hoạch ','Phân công ')) and i.endswith(' tiết')) and not (' tiết kép ' in i or i.startswith(('Thiếu BD ','Thiếu tiết cố định ')))]
 if issues: raise HTTPException(422,'\n'.join(issues[:30]))
 return q

def geometry(c,pid,result):
 term=c.execute('SELECT term_id FROM projects WHERE id=?',(pid,)).fetchone()[0]
 slots={r['id']:dict(r) for r in c.execute('SELECT * FROM slots WHERE term_id=?',(term,))}
 lookup={(r['day'],r['session'],r['period']):i for i,r in slots.items()}
 def anchor(s):
  r=slots[s]
  return lookup.get((r['day'],'Chiều',1),s) if result.get('afternoon_unit')=='block3' and r['session']=='Chiều' else s
 def group(r): return (r.get('unit',r['assignment_id']),anchor(r['slot_id']))
 def destination(s,t):
  if s not in slots or t not in slots: raise HTTPException(422,'Vị trí không hợp lệ')
  a,b=slots[s],slots[t]
  if a['session']!=b['session']: raise HTTPException(422,'Không đổi tiết giữa hai buổi')
  if result.get('afternoon_unit')=='block3' and a['session']=='Chiều':
   if b['period'] not in (1,2,3): raise HTTPException(422,'Chỉ chuyển cụm chiều vào C1–C3')
   v=lookup.get((b['day'],'Chiều',a['period']))
   if v is None: raise HTTPException(422,'Thiếu vị trí cụm chiều')
   return v
  return t
 return slots,anchor,group,destination

def apply(c,pid,base,ops):
 result=copy.deepcopy(base); rows=result['rows']; locks={tuple(x) for x in result.get('manual_locks',[])}
 slots,anchor,group,destination=geometry(c,pid,result)
 fixed={(r['assignment_id'],r['slot_id']) for r in c.execute('SELECT * FROM fixed_lessons WHERE project_id=?',(pid,))}
 for op in ops:
  if not isinstance(op,dict): raise HTTPException(422,'Thao tác không hợp lệ')
  a,s,t=op.get('assignment_id'),op.get('slot_id'),op.get('target_slot_id')
  if type(a)!=int or type(s)!=int: raise HTTPException(422,'Tiết không hợp lệ')
  source=next((r for r in rows if key(r)==(a,s)),None)
  if source is None: raise HTTPException(422,'Không tìm thấy tiết nguồn')
  kind=op.get('kind'); unit=source.get('unit',a)
  moving=[r for r in rows if group(r)==group(source)]
  if result.get('afternoon_unit')=='block3' and slots[s]['session']=='Chiều':
   members={r['assignment_id'] for r in rows if r.get('unit',r['assignment_id'])==unit}
   if any({slots[r['slot_id']]['period'] for r in moving if r['assignment_id']==i}!={1,2,3} for i in members):
    raise HTTPException(422,'Cụm chiều không đầy đủ; cần xếp lại')
  if kind=='remove':
   if any(key(r) in fixed|locks for r in moving): raise HTTPException(422,'Không thể bỏ tiết đã khóa hoặc cố định')
   rows[:]=[r for r in rows if r not in moving]
   continue
  if kind=='lock': locks.update(map(key,moving)); continue
  if kind=='unlock': locks.difference_update(map(key,moving)); continue
  baseline=evaluate(c,pid,result)['issues']
  if kind=='cycle':
   steps=op.get('steps',[])
   if not isinstance(steps,list) or not 1<=len(steps)<=6: raise HTTPException(422,'Chuỗi đổi tiết không hợp lệ')
   changes={}
   for step in steps:
    if not isinstance(step,dict) or any(type(step.get(k))!=int for k in ('assignment_id','slot_id','target_slot_id')): raise HTTPException(422,'Bước đổi tiết không hợp lệ')
    aa,ss,tt=step['assignment_id'],step['slot_id'],step['target_slot_id']
    rr=next((r for r in rows if key(r)==(aa,ss)),None)
    if rr is None or type(tt)!=int or ss==tt: raise HTTPException(422,'Vị trí không hợp lệ')
    members=[r for r in rows if group(r)==group(rr)]
    if result.get('afternoon_unit')=='block3' and slots[ss]['session']=='Chiều':
     ids={r['assignment_id'] for r in rows if r.get('unit',r['assignment_id'])==rr.get('unit',aa)}
     if any({slots[r['slot_id']]['period'] for r in members if r['assignment_id']==i}!={1,2,3} for i in ids): raise HTTPException(422,'Cụm chiều không đầy đủ; cần xếp lại')
    for r in members:
     if group(r)==group(rr):
      if key(r) in fixed|locks or key(r) in changes: raise HTTPException(422,'Tiết khóa hoặc trùng thao tác')
      changes[key(r)]=destination(r['slot_id'],tt)
   if (a,s) not in changes: raise HTTPException(422,'Chuỗi không chứa tiết nguồn')
   for r in rows:
    if key(r) in changes: r['slot_id']=changes[key(r)]
   validate(c,pid,result,baseline)
   added=new_issues(baseline,evaluate(c,pid,result)['issues'])
   if added: raise HTTPException(422,'\n'.join(added[:30]))
   continue
  if kind!='move'  or type(t)!=int or s==t: raise HTTPException(422,'Vị trí đích không hợp lệ')
  axis=op.get('axis','class_id')
  if axis not in ('class_id','teacher_id'): raise HTTPException(422,'Chế độ điều chỉnh không hợp lệ')
  destination(s,t)
  if anchor(s)==anchor(t): raise HTTPException(422,'Cùng cụm học')
  dest=[r for r in rows if r[axis]==source[axis] and anchor(r['slot_id'])==anchor(t)]
  if len(dest)>1 and len({group(r) for r in dest})==1: dest=dest[:1]
  if len(dest)>1: raise HTTPException(422,'Ô đích có nhiều tiết')
  swap=[]
  if dest:
   u=dest[0].get('unit',dest[0]['assignment_id']); swap=[r for r in rows if group(r)==group(dest[0])]
  if any(key(r) in fixed|locks for r in moving+swap): raise HTTPException(422,'Không thể di chuyển tiết đã khóa')
  for r in moving: r['slot_id']=destination(r['slot_id'],t)
  for r in swap: r['slot_id']=destination(r['slot_id'],s)
  validate(c,pid,result,baseline)
 result['manual_locks']=[list(x) for x in sorted(locks)]
 return result

def first_conflict(moves, res, occupancy):
 # Only moved units can introduce a new resource collision.
 moved_at=defaultdict(list)
 for u,v in moves.items():
  for resource in res[u]: moved_at[v,resource].append(u)
 for u,v in moves.items():
  for resource in sorted(res[u]):
   for w in occupancy.get((v,resource),()):
    if w!=u and w not in moves: return u,w
   for w in moved_at[v,resource]:
    if w!=u: return u,w
 return None


def install(m):
 @m.app.post('/api/manual/{rid}')
 def edit(rid:str,data:dict):
  ops=data.get('ops',[]); save=data.get('save',False)
  if not isinstance(ops,list) or len(ops)>500 or type(save)!=bool: raise HTTPException(422,'Yêu cầu không hợp lệ')
  with m.db() as c:
   c.execute('BEGIN IMMEDIATE')
   if not c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone(): raise HTTPException(404,'Chưa có lịch')
   r=c.execute('SELECT * FROM solver_runs WHERE id=?',(rid,)).fetchone()
   if not r: raise HTTPException(404,'Không tìm thấy lịch')
   base=json.loads(r['result']); pid=r['project_id']
   if data.get('project_id')!=pid or base.get('status') not in ('OPTIMAL','FEASIBLE','MANUAL'): raise HTTPException(422,'Phương án không hợp lệ')
   from groups954 import specs
   term=c.execute('SELECT term_id FROM projects WHERE id=?',(pid,)).fetchone()[0]
   from groups954 import issues as group_issues
   specs(c,term,base.get('session_scope','both'),None if base.get('class_ids') is None else set(base['class_ids']))
   problems=group_issues(c,term,base)
   if base.get('status')=='MANUAL':
    problems=[x for x in problems if not x.startswith('Nhóm ghép [')]
   if problems: raise HTTPException(422,'TKB nhóm ghép không hợp lệ; cần xếp lại: '+'; '.join(problems))
   if data.get('preview'):
    current=apply(c,pid,base,ops)
    src=data['preview']; a,s,t=src['assignment_id'],src['slot_id'],src['target_slot_id']; axis=src['axis']
    if axis not in ('class_id','teacher_id'): raise HTTPException(422,'Chế độ không hợp lệ')
    rows=current['rows']; source=next((r for r in rows if key(r)==(a,s)),None)
    if source is None or s==t: raise HTTPException(422,'Vị trí không hợp lệ')
    slotmap,anchor,unit,destination=geometry(c,pid,current)
    if t not in slotmap or s not in slotmap: raise HTTPException(422,'Vị trí không hợp lệ')
    destination(s,t)
    t=anchor(t)
    if anchor(s)==t: raise HTTPException(422,'Cùng cụm học')
    def step(r,target): return dict(assignment_id=r['assignment_id'],slot_id=r['slot_id'],target_slot_id=target)
    options=[]; errors=[]
    before_quality=evaluate(c,pid,current); before=snapshot(before_quality)
    term=c.execute('SELECT term_id FROM projects WHERE id=?',(pid,)).fetchone()[0]
    slots=[r['id'] for r in c.execute("SELECT id FROM slots WHERE term_id=? AND activity!='Không sử dụng'",(term,))]
    slots=list(dict.fromkeys(anchor(v) for v in slots if slotmap[v]['session']==slotmap[s]['session'] and (slotmap[v]['session']!='Chiều' or current.get('afternoon_unit')!='block3' or slotmap[v]['period'] in (1,2,3))))
    groups=defaultdict(list)
    for r in rows: groups[unit(r)].append(r)
    fixed={(r['assignment_id'],r['slot_id']) for r in c.execute('SELECT * FROM fixed_lessons WHERE project_id=?',(pid,))}|{tuple(x) for x in current.get('manual_locks',[])}
    locked={u for u,rs in groups.items() if any(key(r) in fixed for r in rs)}
    def resources(rs): return {(k,r[k]) for r in rs for k in ('class_id','teacher_id','room_id') if r.get(k) is not None}
    res={u:resources(rs) for u,rs in groups.items()}
    occupancy=defaultdict(list)
    for u,rs in res.items():
     for resource in rs: occupancy[u[1],resource].append(u)
    from collections import deque
    import time
    start=unit(source); queue=deque(); seen=set(); deadline=time.monotonic()+5; tested=0; truncated=False
    def enqueue(moves):
     nonlocal truncated
     signature=frozenset(moves.items())
     if signature in seen: return
     if len(seen)>=1500 or time.monotonic()>=deadline:
      truncated=True; return
     seen.add(signature); queue.append(moves)
    def eligible(u,v):
     if u in locked or v==u[1]: return False
     try:
      return all(slotmap[destination(r['slot_id'],v)]['activity']!='Không sử dụng' for r in groups[u])
     except HTTPException: return False
    if eligible(start,t): enqueue({start:t})
    else: errors.append('Tiết đã khóa hoặc vị trí đích không khả dụng')
    while queue and time.monotonic()<deadline and tested<1500:
     moves=queue.popleft(); tested+=1
     conflict=first_conflict(moves,res,occupancy)
     if conflict:
      u,w=conflict
      if w in moves or w in locked: continue
      if len(moves)>=6: truncated=True; continue
      for v in dict.fromkeys([u[1],anchor(s)]+slots):
       if eligible(w,v): enqueue({**moves,w:v})
      continue
     op=dict(kind='cycle',assignment_id=a,slot_id=s,steps=[step(groups[u][0],v) for u,v in moves.items()])
     try: candidate=apply(c,pid,current,[op])
     except HTTPException as e:
      if not errors: errors.append(str(e.detail))
      continue
     changes=[dict(before,target_slot_id=after['slot_id']) for before,after in zip(rows,candidate['rows']) if before['slot_id']!=after['slot_id']]
     q=evaluate(c,pid,candidate)
     options.append(dict(op=op,changes=changes,impact=impact(changes,op['steps']),**compare(before_quality,q,before)))
     if len(options)>=12:
      truncated=True; break
    options.sort(key=rank)
    options=options[:5]
    return dict(options=options,errors=errors,before=before,tested=tested,limited=bool(queue) or truncated)
   result=apply(c,pid,base,ops); result['status']='MANUAL'; result['parent_run_id']=rid
   if save:
    result['run_id']=uuid.uuid4().hex
    c.execute('INSERT INTO solver_runs VALUES (?,?,?,?)',(result['run_id'],pid,datetime.datetime.now().isoformat(),json.dumps(result,ensure_ascii=False)))
   return result
