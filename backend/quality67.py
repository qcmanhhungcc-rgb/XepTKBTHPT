from collections import defaultdict, Counter
import json
from fastapi import HTTPException
from double_periods import eligible

def stats(groups):
 out=[]
 for key, sessions in groups.items():
  n=sum(len(p) for p in sessions.values()); gaps=sum(max(p)-min(p)+1-len(p) for p in sessions.values() if p)
  out.append(dict(id=key,periods=n,days=len({d for d,b in sessions}),sessions=len(sessions),gaps=gaps))
 return sorted(out,key=lambda r:(-r['gaps'],r['id']))

def evaluate(c,pid,result):
 term=c.execute('SELECT term_id FROM projects WHERE id=?',(pid,)).fetchone()[0]
 scope=result.get('class_ids'); selected=None if scope is None else set(scope)
 plans={r['id']:dict(r) for r in c.execute('SELECT * FROM plans WHERE term_id=?',(term,)) if selected is None or r['class_id'] in selected}
 aa={r['id']:dict(r) for r in c.execute('SELECT a.*,p.class_id,p.subject_id,p.session,p.activity FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE p.term_id=?',(term,)) if r['plan_id'] in plans}
 session={'morning':'Sáng','afternoon':'Chiều'}.get(result.get('session_scope'))
 if session:
  plans={i:p for i,p in plans.items() if p['session']==session}
  aa={i:a for i,a in aa.items() if a['plan_id'] in plans}
 from afternoon955 import effective_rows
 aa={a['id']:a for a in effective_rows(c,term,aa.values())}
 if result.get('afternoon_unit')=='block3':
  from afternoon955 import expanded
  plans={i:expanded(p) for i,p in plans.items()}
  aa={i:expanded(a) for i,a in aa.items()}
 slots={r['id']:dict(r) for r in c.execute('SELECT * FROM slots WHERE term_id=?',(term,))}
 rules={t:list(c.execute('SELECT * FROM '+t+' WHERE project_id=?',(pid,))) for t in ('teacher_rules','class_rules','subject_rules','room_rules')}
 occupied={(r['class_id'],r['slot_id']) for r in c.execute('SELECT * FROM class_activities WHERE project_id=?',(pid,))}
 issues=[]; counts=Counter(); seen=set(); resources=defaultdict(set); groups={t:defaultdict(lambda:defaultdict(set)) for t in ('teacher','class')}; subjects=defaultdict(list); targets=defaultdict(set); preferences=[]; position_cost=0; position_units=defaultdict(set)
 from group_report956 import valid_groups, resource_key
 valid=valid_groups(c,term,result)
 for r in result['rows']:
  i,s=r['assignment_id'],r['slot_id']; a=aa.get(i); slot=slots.get(s)
  if not a or not slot: issues.append(f'Phân công/vị trí không còn hợp lệ: {i}/{s}'); continue
  if (i,s) in seen: issues.append(f'Trùng bản ghi {i}/{s}'); continue
  seen.add((i,s)); counts[i]+=1
  if any(r.get(k)!=a[k] for k in ('class_id','teacher_id','subject_id','room_id')): issues.append(f'Phân công đã thay đổi: {i}')
  if slot['activity']=='Không sử dụng' or not eligible(a,slot,rules,occupied): issues.append(f'Vị trí không hợp lệ: {i}/{s}')
  time=(slot['day'],slot['session'],slot['period']); unit=resource_key(r,valid)
  for t,k in [('teacher','teacher_id'),('class','class_id'),('room','room_id'),('subject','subject_id')]:
   key=a[k]
   if key is None: continue
   resources[t,key,time].add(i if t=='class' else unit); targets[t+'_rules',key].add(s); position_units[t+'_rules',key,s].add(unit)
   if t in groups: groups[t][key][time[:2]].add(time[2])
  subjects[a['class_id'],a['subject_id'],*time[:2]].append((time[2],i,a['activity']))
 for (t,k,time),units in resources.items():
  if t!='subject' and len(units)>1: issues.append(f'Trùng {t} {k}: {time}')
 for i,a in aa.items():
  if counts[i]!=a['periods']: issues.append(f'Phân công {i}: {counts[i]}/{a["periods"]} tiết')
 for i,p in plans.items():
  n=sum(counts[k] for k,a in aa.items() if a['plan_id']==i)
  if n!=p['periods']: issues.append(f'Kế hoạch {i}: {n}/{p["periods"]} tiết')
 double={r['subject_id']:r['pairs'] for r in c.execute('SELECT * FROM double_period_rules WHERE project_id=? AND enabled=1',(pid,))}; pairs=Counter()
 for (cl,sub,d,b),entries in subjects.items():
  e=sorted(entries)
  if b=='Chiều' and result.get('afternoon_unit')=='block3':
   if [v[0] for v in e]!=[1,2,3] or len({v[1] for v in e})!=1: issues.append(f'Lớp {cl}: cụm chiều không hợp lệ')
   continue
  if len(e)==2 and double.get(sub) and e[1][0]==e[0][0]+1 and e[0][1]==e[1][1] and e[0][2]==e[1][2]=='Chính khóa': pairs[cl,sub]+=1
  elif len(e)>1: issues.append(f'Lớp {cl}, môn {sub}: lặp môn trong buổi {d}/{b}')
 for cl,sub in {(a['class_id'],a['subject_id']) for a in aa.values() if a['activity']=='Chính khóa' and a['session']!='Chiều'}:
  if pairs[cl,sub]!=double.get(sub,0): issues.append(f'Lớp {cl}, môn {sub}: tiết kép {pairs[cl,sub]}/{double.get(sub,0)}')
 fixed=[r for r in c.execute('SELECT * FROM fixed_lessons WHERE project_id=?',(pid,)) if r['assignment_id'] in aa]
 for r in fixed:
  if (r['assignment_id'],r['slot_id']) not in seen: issues.append(f'Thiếu tiết cố định {r["id"]}')
 for t,rs in rules.items():
  for r in rs:
   k=r['target_id']; kind=r['kind']; ss=targets[t,k]
   if selected is not None and (not ss or (kind=='Bắt buộc dạy' and t!='class_rules')): continue
   if session and kind=='Bắt buộc dạy' and slots.get(r['slot_id'],{}).get('session')!=session: continue
   if kind=='Bắt buộc dạy' and r['slot_id'] not in ss: issues.append(f'Thiếu BD {t}/{k}/{r["slot_id"]}')
   if kind in ('Tối đa tiết mỗi ngày','Tối đa tiết mỗi buổi'):
    n=Counter((slots[s]['day'],slots[s]['session'] if kind.endswith('buổi') else '') for s in ss)
    if any(v>r['limit_value'] for v in n.values()): issues.append(f'Vượt giới hạn {t}/{k}')
   if kind in ('Ưu tiên tiết','Hạn chế tiết') and ss: preferences.append(int((r['slot_id'] in ss)==(kind=='Ưu tiên tiết')))
 from groups954 import issues as group_issues
 issues.extend(group_issues(c,term,result))
 ts,cs=stats(groups['teacher']),stats(groups['class']); expected=sum(p['periods'] for p in plans.values()); actual=sum(counts.values())
 def compact(rows):
  n=sum(r['periods'] for r in rows); g=sum(r['gaps'] for r in rows); return round(100*n/(n+g),2) if n else None
 from quality_limits import assess
 advanced=assess(c,pid,result,slots,aa,occupied)
 for t,rs in rules.items():
  for r in rs:
   if r['kind'] in ('Ưu tiên tiết','Hạn chế tiết'):
    position_cost+=len(position_units[t,r['target_id'],r['slot_id']])*(r['weight'] or 1)*advanced['profile']['weights']['position']/100*(1 if r['kind']=='Hạn chế tiết' else -1)
 issues.extend(f'Ràng buộc bắt buộc {r["group"]}/{r["id"]}: {r["rule"]} ({r["amount"]})' for r in advanced["details"] if r["mode"]=="hard")
 from reserve946 import assess as reserve_assess, issues as reserve_issues
 reserve=reserve_assess(c,pid,result,slots); issues.extend(reserve_issues(reserve))
 from teacher_quality504 import report as teacher_report
 for a in aa.values():
  if a['teacher_id'] is not None: groups['teacher'][a['teacher_id']]
 teacher_quality=teacher_report(groups['teacher'],advanced['details'],selected is not None,result.get('session_scope'))
 from class_quality505 import report as class_report
 for p in plans.values(): groups['class'][p['class_id']]
 class_quality=class_report(groups['class'],subjects,advanced['details'],occupied,slots,selected is not None,result.get('session_scope'))
 from subject_quality506 import report as subject_report
 subject_quality=subject_report(subjects,aa,double,advanced['details'],result)
 q=dict(subject_quality=subject_quality,class_quality=class_quality,teacher_quality=teacher_quality,reserve=reserve,position_cost=position_cost,advanced=advanced,scope=scope,expected=expected,actual=actual,issues=issues,teachers=ts,classes=cs,fixed_total=len(fixed),fixed_ok=sum((r['assignment_id'],r['slot_id']) in seen for r in fixed),criteria=[compact(ts),compact(cs),round(100*sum(preferences)/len(preferences),2) if preferences else None],pairs=sum(pairs.values()))

 from quality_dashboard import summarize
 q["dashboard"]=summarize(q,result.get("session_scope"))
 from quality_detail4b import enrich
 from teacher_limits import load as load_teacher_limits
 enrich(q, load_teacher_limits(c,pid), plans, aa, counts)
 return q

def labels(c):
 return {k:{r["id"]:r["name"] for r in c.execute("SELECT id,name FROM "+k)} for k in ("teachers","classes","subjects")}

def install(m):
 @m.app.get('/api/solver/quality/{rid}')
 def quality(rid:str, download:bool=False):
  with m.db() as c:
   c.execute('BEGIN')
   if not c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone(): raise HTTPException(404,'Chưa có kết quả')
   r=c.execute('SELECT * FROM solver_runs WHERE id=?',(rid,)).fetchone()
   if not r: raise HTTPException(404,'Không tìm thấy kết quả')
   result=json.loads(r['result']); q=evaluate(c,r['project_id'],result)
   if download:
    from quality_export import response
    return response([dict(id=rid,name=result.get('name') or 'TKB '+r['created'][:19],quality=q)],labels(c))
   return q

 @m.app.post('/api/solver/compare/{pid}')
 def compare_runs(pid:int, ids:list[str], download:bool=False):
  from comparison510 import compare
  if not 2<=len(ids)<=10 or len(set(ids))!=len(ids): raise HTTPException(400,'Chọn từ 2 đến 10 phiên bản khác nhau')
  with m.db() as c:
   c.execute('BEGIN')
   if not c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone(): raise HTTPException(404,'Chưa có kết quả')
   items=[]
   for rid in ids:
    r=c.execute('SELECT * FROM solver_runs WHERE id=? AND project_id=?',(rid,pid)).fetchone()
    if not r: raise HTTPException(404,'Không tìm thấy phiên bản trong phương án')
    result=json.loads(r['result'])
    items.append((dict(id=rid,name=result.get('name') or 'TKB '+r['created'][:19],created=r['created']),result,evaluate(c,pid,result)))
   report=compare(items)
   if download:
    from quality_export import response
    return response(report["rows"],labels(c),report["comparable"],report["recommended_ids"])
   return report
