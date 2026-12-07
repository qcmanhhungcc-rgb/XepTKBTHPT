import json, uuid, datetime, os, time, threading, sqlite3
from collections import Counter
from collections import defaultdict
from fastapi import HTTPException
from double_periods import eligible
from performance509 import candidate_index, candidate_positions, SearchMetrics

def decision_groups(valid, slots):
 """Keep period-level accounting while sharing complete afternoon blocks."""
 afternoon=defaultdict(dict)
 for sid in valid:
  slot=slots[sid]
  if slot['session']=='Chiều': afternoon[slot['day']][slot['period']]=sid
  else: yield (sid,)
 for day, periods in afternoon.items():
  if 2<=day<=8 and all(n in periods for n in (1,2,3)):
   yield tuple(periods[n] for n in (1,2,3))

def adjacent_pairs(entries):
 index=defaultdict(list)
 for n,v,u,activity in entries:
  if activity=='Chính khóa': index[u,n].append(v)
 for n,v,u,activity in entries:
  if activity=='Chính khóa':
   for w in index.get((u,n+1),()): yield n,v,u,w


def solve(c,pid,seconds,class_ids=None,workers=4,hint_id=None,keep=False,job=None,session_scope="both", base_run_id=None, feasibility_only=False):
 started=time.monotonic()
 p=c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()
 if not p: raise HTTPException(404,'Không tìm thấy phương án')
 term=p['term_id'];
 base=None
 if base_run_id is not None:
  from reschedule507 import load
  base=load(c,pid,base_run_id,class_ids,session_scope)
  requested_ids,requested_scope=class_ids,session_scope
  class_ids,session_scope=None,'both'
  hint_id=base_run_id
  keep=True
 from groups954 import specs, split
 slots={s['id']:dict(s) for s in c.execute('SELECT * FROM slots WHERE term_id=?',(term,)) if s['activity']!='Không sử dụng'}
 aa={a['id']:dict(a) for a in c.execute('SELECT a.*,p.class_id,p.subject_id,p.session,p.activity FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE p.term_id=?',(term,))}
 if session_scope not in ('both','morning','afternoon'): raise HTTPException(422,'Phạm vi buổi không hợp lệ')
 session={'morning':'Sáng','afternoon':'Chiều'}.get(session_scope)
 if session:
  slots={i:s for i,s in slots.items() if s['session']==session}
  aa={i:a for i,a in aa.items() if a['session'] in (session,'Cả hai')}
 selected=set(class_ids) if class_ids is not None else None
 if selected is not None:
  if not selected: raise HTTPException(422,'Chọn ít nhất một lớp')
  aa={i:a for i,a in aa.items() if a['class_id'] in selected}
 from afternoon955 import effective_rows
 aa={a['id']:a for a in effective_rows(c,term,aa.values())}
 plan_counts=Counter()
 for a in aa.values(): plan_counts[a['plan_id']]+=a['periods']
 errors=[]; planned=set()
 for r in c.execute('SELECT p.*,cl.name cls,s.name subject,COALESCE(SUM(a.periods),0) n FROM plans p JOIN classes cl ON cl.id=p.class_id JOIN subjects s ON s.id=p.subject_id LEFT JOIN assignments a ON a.plan_id=p.id WHERE p.term_id=? GROUP BY p.id',(term,)):
  if selected is not None and r['class_id'] not in selected: continue
  if session and r['session'] not in (session,'Cả hai'): continue
  if session and r['session']=='Cả hai' and r['periods']: errors.append(f"{r['cls']} – {r['subject']}: cần xác định buổi cụ thể")
  if r['periods']>0: planned.add(r['class_id'])
  if r['periods']>0 and plan_counts[r['id']]!=r['periods']: errors.append(f"{r['cls']} – {r['subject']} ({r['activity']}, {r['session']}): đã phân {r['n']}/{r['periods']} tiết")
 if selected is not None and selected-planned: errors.append('Lớp chưa có kế hoạch: '+', '.join(map(str,sorted(selected-planned))))
 if errors: raise HTTPException(422,'Cần điều chỉnh kế hoạch/phân công: '+'; '.join(errors))
 if not aa or not slots: raise HTTPException(422,'Chưa có phân công hoặc khung thời gian')
 from afternoon955 import expanded
 aa={i:expanded(a) for i,a in aa.items() if a['periods']>0}
 if any(a['session']=='Cả hai' for a in aa.values()): raise HTTPException(422,'Cần xác định buổi cụ thể trước khi xếp cụm chiều')
 rules={t:list(c.execute('SELECT * FROM '+t+' WHERE project_id=?',(pid,))) for t in ('teacher_rules','class_rules','subject_rules','room_rules')}
 occupied={(r['class_id'],r['slot_id']) for r in c.execute('SELECT * FROM class_activities WHERE project_id=?',(pid,))}
 from preflight301 import build_units, check_units
 units,unit_counts=build_units(c,term,aa,session_scope,selected)
 problems=check_units(c,pid,aa,units,unit_counts,slots,rules,occupied,selected,session,solver_diagnostics=True)
 if selected is None:
  from constraint_catalog502 import audit_position
  problems.extend(message for level,message in audit_position(rules,set(slots)) if level=='Lỗi')
 if problems:
  from diagnosis503 import preflight_report
  report=preflight_report(problems)
  if job is not None: job['diagnosis']=report
  raise HTTPException(422,'Kiểm tra trước khi xếp: '+'; '.join(report['issues']))
 preflight_seconds=time.monotonic()-started
 from ortools.sat.python import cp_model
 from optimization import load as load_profile
 profile=load_profile(c,pid)
 model_started=time.monotonic()
 model=cp_model.CpModel(); x={}; resources=defaultdict(list); penalties=[]; pairs=defaultdict(list); buckets=defaultdict(list)
 from conflict3c import mark, analyze
 from conflict_report import names, entity, resource_label
 catalog=names(c)
 conflict_groups=[]
 double={(r["subject_id"]):r["pairs"] for r in c.execute("SELECT * FROM double_period_rules WHERE project_id=? AND enabled=1",(pid,))}
 def targets(ids):
  return {(t,aa[i][k]) for i in ids for t,k in [('teacher_rules','teacher_id'),('class_rules','class_id'),('subject_rules','subject_id'),('room_rules','room_id')] if aa[i][k] is not None}
 blocked={(t,r['target_id'],r['slot_id']) for t,rs in rules.items() for r in rs if r['kind']=='Cấm tiết'}
 from constraint_catalog502 import SOFT_POSITION
 preferences=defaultdict(list)
 for t,rs in rules.items():
  for r in rs:
   if r['kind'] in SOFT_POSITION: preferences[t,r['target_id'],r['slot_id']].append(r)
 def allowed(a,s):
  return (a['class_id'],s['id']) not in occupied and a['session'] in ('Cả hai',s['session']) and (not s['activity'] or s['activity']=='Linh hoạt' or s['activity']==a['activity']) and not any((t,a[k],s['id']) in blocked for t,k in [('teacher_rules','teacher_id'),('class_rules','class_id'),('subject_rules','subject_id'),('room_rules','room_id')])
 slot_index=candidate_index(slots)
 target_cache=[targets(ids) for ids in units]
 for u,ids in enumerate(units):
  if job and job['stop'].is_set(): return {'status':'CANCELLED','seconds':0,'rows':[]}
  a=aa[ids[0]]; ts=target_cache[u]; valid=candidate_positions(ids,aa,slots,slot_index,allowed)
  if len(valid)<unit_counts[u]: raise HTTPException(422,'Thiếu vị trí: '+a['code'])
  if a['session']=='Chiều' and a['periods']%3: raise HTTPException(422,f"{a['code']}: phân công chiều {a['periods']} tiết phải chia hết cho 3")
  groups=list(decision_groups(valid,slots))
  valid=[s for group in groups for s in group]
  for group in groups:
   v=model.NewBoolVar(f'x{u}_{group[0]}')
   for s in group: x[u,s]=v
  for s in valid:
   v=x[u,s]
   for t,k in ts: resources[t,k,s].append(v)
   for t,k in ts:
    for r in preferences[t,k,s]:
     penalties.append(v*(r['weight'] or 1)*profile['weights']['position']*100*(1 if r['kind']=='Hạn chế tiết' else -1))
  start=len(model.Proto().constraints)
  model.Add(sum(x[u,s] for s in valid)==unit_counts[u])
  mark(model,conflict_groups,start,"Đủ tiết phân công: "+"; ".join(f"{entity(catalog,'classes',aa[i]['class_id'])} – {entity(catalog,'subjects',aa[i]['subject_id'])} – {entity(catalog,'teachers',aa[i]['teacher_id'])}" for i in ids))
  for i in ids:
   for sid in valid:
    slot=slots[sid]; key=(aa[i]['class_id'],a['subject_id'],slot['day'],slot['session'])
    buckets[key].append((slot['period'],x[u,sid],u,a['activity']))
 for (t,k,s),vs in resources.items():
  if t!='subject_rules':
   start=len(model.Proto().constraints)
   model.Add(sum(vs)<=1)
   mark(model,conflict_groups,start,resource_label(catalog,slots,t,k,s))
 for key, entries in buckets.items():
  cl,subject,day,bucket_session=key
  if bucket_session=='Chiều': continue
  total=sum(v for _,v,_,_ in entries)
  if not double.get(subject,0):
   model.Add(total<=1); continue
  candidates=[]
  for n,v,u,w in adjacent_pairs(entries):
   pair=model.NewBoolVar(f'pair_{cl}_{subject}_{day}_{bucket_session}_{u}_{n}')
   model.Add(pair<=v); model.Add(pair<=w); model.Add(pair>=v+w-1)
   candidates.append(pair); pairs[cl,subject].append(pair)
  model.Add(total<=2)
  model.Add(total<=1+sum(candidates))
 active=set().union(*target_cache)
 for t,rs in rules.items():
  for r in rs:
   k=r['target_id']; kind=r['kind']
   if selected is not None and (t,k) not in active: continue
   if selected is not None and kind=='Bắt buộc dạy' and t!='class_rules': continue # global obligation cannot be evaluated in isolated trial
   if session and kind=='Bắt buộc dạy' and c.execute('SELECT 1 FROM slots WHERE id=? AND session<>?',(r['slot_id'],session)).fetchone(): continue
   if kind=='Bắt buộc dạy': model.Add(sum(resources[t,k,r['slot_id']])>=1)
   elif kind in ('Tối đa tiết mỗi ngày','Tối đa tiết mỗi buổi'):
    buckets=defaultdict(list)
    for s,slot in slots.items(): buckets[slot['day'],slot['session'] if kind.endswith('buổi') else ''].extend(resources[t,k,s])
    for vs in buckets.values(): model.Add(sum(vs)<=r['limit_value'])
   elif kind not in ('Cấm tiết','Ưu tiên tiết','Hạn chế tiết'): raise HTTPException(422,'Ràng buộc chưa hỗ trợ: '+kind)
 index=defaultdict(list)
 for u,ids in enumerate(units):
  for i in ids: index[i].append(u)
 for f in c.execute('SELECT * FROM fixed_lessons WHERE project_id=?',(pid,)):
  if f['assignment_id'] not in aa: continue
  vs=[x[u,f['slot_id']] for u in index[f['assignment_id']] if (u,f['slot_id']) in x]
  if not vs: raise HTTPException(422,'Tiết cố định không hợp lệ: '+f['name'])
  start=len(model.Proto().constraints)
  model.Add(sum(vs)==1)
  mark(model,conflict_groups,start,"Tiết cố định: "+str(f["name"]))
 for cl,subject in {(a['class_id'],a['subject_id']) for a in aa.values() if a['activity']=='Chính khóa' and a['session']!='Chiều'}:
  start=len(model.Proto().constraints)
  model.Add(sum(pairs[cl,subject])==double.get(subject,0))
  mark(model,conflict_groups,start,f"Số cặp tiết kép: lớp {entity(catalog,'classes',cl)}, môn {entity(catalog,'subjects',subject)}")
 import teacher_limits
 if selected is None:
  totals=Counter()
  for u,ids in enumerate(units):
   a=aa[ids[0]]; totals[a['teacher_id'],a['session']]+=unit_counts[u]
  for tid,cfg in teacher_limits.load(c,pid).items():
   lo=cfg.get('min_session',{}); hi=cfg.get('max_session',{})
   for buoi in ('Sáng','Chiều'):
    n=totals[tid,buoi]
    if not n or totals[tid,'Cả hai']: continue
    minimum=lo.get('value',1) if lo.get('mode')=='hard' else 1
    maximum=hi.get('value',10) if hi.get('mode')=='hard' else 10
    if n<minimum or minimum>maximum or (buoi=='Chiều' and maximum<3):
     name=c.execute('SELECT name FROM teachers WHERE id=?',(tid,)).fetchone()[0]
     raise HTTPException(422,f'{name}: {n} tiết {buoi}, không đáp ứng giới hạn {minimum}–{maximum} tiết/buổi và cụm chiều 3 tiết')
 start=len(model.Proto().constraints)
 teacher_limits.apply(model,c,pid,slots,resources,penalties,{a['teacher_id'] for a in aa.values()},selected is not None)
 mark(model,conflict_groups,start,"Khối mô hình giới hạn giáo viên")
 import class_limits
 start=len(model.Proto().constraints)
 class_limits.apply(model,c,pid,slots,resources,penalties,{a['class_id'] for a in aa.values()},False,occupied)
 mark(model,conflict_groups,start,"Khối mô hình giới hạn lớp")
 import subject_limits
 start=len(model.Proto().constraints)
 subject_limits.apply(model,c,pid,slots,x,units,aa,penalties)
 mark(model,conflict_groups,start,"Khối mô hình giới hạn môn")
 import reserve946
 start=len(model.Proto().constraints)
 reserve946.apply(model,c,pid,slots,resources,penalties,selected is not None)
 mark(model,conflict_groups,start,"Dự phòng")
 hint_count=0
 if hint_id:
  old=c.execute('SELECT result FROM solver_runs WHERE id=? AND project_id=?',(hint_id,pid)).fetchone() if c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone() else None
  if not old: raise HTTPException(422,'Không tìm thấy TKB gợi ý')
  hints={(r['assignment_id'],r['slot_id']) for r in json.loads(old[0]).get('rows',[]) if r.get('assignment_id') in aa}
  hinted=set()
  for (u,s),v in x.items():
   if all((i,s) in hints for i in units[u]):
    if v.Index() not in hinted:
     model.AddHint(v,1); hinted.add(v.Index()); hint_count+=1
    if keep: penalties.append(-v*10000)
 if base is not None:
  from reschedule507 import pin
  required=pin(model,x,units,aa,slots,base,requested_ids,requested_scope)
 if not feasibility_only: model.Minimize(sum(penalties))
 validation=model.Validate()
 if validation: raise HTTPException(422,"Mô hình không hợp lệ: "+validation)
 solver=cp_model.CpSolver(); solver.parameters.max_time_in_seconds=seconds; solver.parameters.num_search_workers=workers
 if feasibility_only: solver.parameters.stop_after_first_solution=True
 build_seconds=time.monotonic()-started
 model_seconds=time.monotonic()-model_started
 if job and job['stop'].is_set(): return {'status':'CANCELLED','seconds':0,'rows':[]}
 metrics=SearchMetrics()
 class Progress(cp_model.CpSolverSolutionCallback):
  def on_solution_callback(self):
   metrics.record(self.WallTime(),self.ObjectiveValue(),self.BestObjectiveBound())
   if job:
    job.update(**metrics.report(),objective=metrics.objective,bound=metrics.bound)
    if job['stop'].is_set(): self.StopSearch()
 done=threading.Event()
 def watch():
  while not done.wait(.1):
   if job['stop'].is_set(): solver.StopSearch()
 if job:
  job['phase']='solving'; threading.Thread(target=watch,daemon=True).start()
 search_started=time.monotonic()
 try: status=solver.Solve(model,Progress())
 finally: done.set()
 search_seconds=time.monotonic()-search_started
 result={'afternoon_unit':'block3','session_scope':session_scope,'status':solver.StatusName(status),'seconds':solver.WallTime(),'rows':[], 'warnings':errors, 'optimization_profile':profile,'performance':{'build_seconds':build_seconds,'preflight_seconds':preflight_seconds,'model_seconds':model_seconds,'search_elapsed_seconds':search_seconds,'workers':workers,'variables':len({v.Index() for v in x.values()}),'candidate_positions':len(x),'model_variables':len(model.Proto().variables),'model_constraints':len(model.Proto().constraints),'hints':hint_count,'keep':keep,'stopped':bool(job and job['stop'].is_set())}, 'class_ids':sorted(selected) if selected is not None else None}
 result['performance'].update(metrics.report())
 if not feasibility_only and status==cp_model.INFEASIBLE and not (job and job['stop'].is_set()):
  from diagnosis503 import explain
  report=explain('INFEASIBLE')
  try:
   core=analyze(model,conflict_groups,job['stop'] if job else None)
   report['conflict_core']=core
   if core['groups']:
    report['message']='CP-SAT xác nhận mô hình vô nghiệm. Đã xác định nhóm ràng buộc liên quan.'
   else:
    report['actions'].append('Chưa xác định được nhóm xung đột trong phạm vi phân tích.')
  except Exception:
   report['actions'].append('Không thực hiện được phân tích CP-SAT bổ sung.')
  result['diagnosis']=report
 result_started=time.monotonic()
 if status in (cp_model.OPTIMAL,cp_model.FEASIBLE):
  for (u,s),v in x.items():
   if solver.Value(v):
    for i in units[u]:
     a=aa[i]; result['rows'].append(dict(assignment_id=i,slot_id=s,class_id=a['class_id'],teacher_id=a['teacher_id'],subject_id=a['subject_id'],room_id=a['room_id'],unit=u))
  result['performance'].update(objective=solver.ObjectiveValue(),objective_bound=solver.BestObjectiveBound())
  counts=Counter(r['assignment_id'] for r in result['rows'])
  for i,a in aa.items():
   if counts[i]!=a['periods']: raise RuntimeError('Sai số tiết kết quả')
  if base is not None:
   from reschedule507 import verify
   verify(result['rows'],aa,slots,requested_ids,requested_scope,required)
   locks=base.get('manual_locks',[])
   if not {tuple(k) for k in locks} <= {(r['assignment_id'],r['slot_id']) for r in result['rows']}:
    raise HTTPException(422,'Kết quả làm mất tiết khóa')
   result['manual_locks']=locks
   from reschedule_report571 import compare
   result['reschedule_report']=compare(base,result['rows'],slots,requested_ids,requested_scope)
   result['reschedule']={'base_run_id':base_run_id,'class_ids':requested_ids,'session_scope':requested_scope,'preserved_periods':len(required)}
  from result_guard943 import validate
  validate(c,pid,result)
  result["reserve"]=reserve946.assess(c,pid,result,slots)
  failures=reserve946.issues(result["reserve"])
  if failures: raise HTTPException(422,"; ".join(failures[:20]))
  result['performance']['result_validation_seconds']=time.monotonic()-result_started
  if feasibility_only:
   result['status']='CANCELLED' if job and job['stop'].is_set() else 'FEASIBLE'
   return result
  result['run_id']=uuid.uuid4().hex
  c.execute('CREATE TABLE IF NOT EXISTS solver_runs (id TEXT PRIMARY KEY, project_id INTEGER, created TEXT, result TEXT)')
  c.execute('INSERT INTO solver_runs VALUES (?,?,?,?)',(result['run_id'],pid,datetime.datetime.now().isoformat(),json.dumps(result,ensure_ascii=False)))
 if job and job['stop'].is_set() and not result.get('run_id'): result['status']='CANCELLED'
 return result

def execute_snapshot(m, pid, seconds, ids=None, workers=4, hint_id=None, keep=False, job=None, session_scope='both', base_run_id=None):
 """Solve on a private copy; publish only if the live database is unchanged."""
 from contextlib import closing
 snapshot_started=time.monotonic()
 with m.db() as live, closing(sqlite3.connect(':memory:')) as snapshot:
  snapshot.row_factory=sqlite3.Row
  snapshot.execute('PRAGMA foreign_keys=ON')
  version=live.execute('PRAGMA data_version').fetchone()[0]
  live.backup(snapshot)
  if live.execute('PRAGMA data_version').fetchone()[0]!=version:
   raise HTTPException(409,'Dữ liệu thay đổi khi tạo bản chụp. Hãy xếp lại TKB.')
  snapshot_seconds=time.monotonic()-snapshot_started
  result=solve(snapshot,pid,seconds,ids,workers,hint_id,keep,job,session_scope,**({'base_run_id':base_run_id} if base_run_id is not None else {}))
  if job and job['stop'].is_set() and not (job.get('keep_result') and result.get('run_id') and result.get('status') in ('FEASIBLE','OPTIMAL')):
   from diagnosis503 import explain
   return {'status':'CANCELLED','seconds':result.get('seconds',0),'rows':[],'diagnosis':explain('CANCELLED')}
  result.setdefault('performance', {})['snapshot_seconds']=snapshot_seconds
  if not result.get('run_id'):
   from diagnosis503 import explain
   diagnosis=explain(result.get('status'))
   if diagnosis: result.setdefault('diagnosis',diagnosis)
   return result
  live.execute('BEGIN IMMEDIATE')
  if live.execute('PRAGMA data_version').fetchone()[0]!=version:
   raise HTTPException(409,'Dữ liệu đã thay đổi trong khi xếp. Hãy xếp lại TKB.')
  # Serialize cancellation against the final commit, not the search.
  from contextlib import nullcontext
  with job['publish_lock'] if job else nullcontext():
   if job and job['stop'].is_set():
    if not (job.get('keep_result') and result.get('status') in ('FEASIBLE','OPTIMAL')): return {'status':'CANCELLED','seconds':result.get('seconds',0),'rows':[]}
    result['performance']['ended_early']=True
   live.execute('CREATE TABLE IF NOT EXISTS solver_runs (id TEXT PRIMARY KEY, project_id INTEGER, created TEXT, result TEXT)')
   live.execute('INSERT INTO solver_runs VALUES (?,?,?,?)',(result['run_id'],pid,datetime.datetime.now().isoformat(),json.dumps(result,ensure_ascii=False)))
   live.commit()
   if job: job['published']=True
  return result

def install(m):
 jobs={}; lock=threading.Lock(); direct_jobs={}
 def shutdown():
  m.activity_gate.begin_shutdown()
  with lock:
   active=list(jobs.values())+list(direct_jobs.values())
  for job in active:
   with job['publish_lock']:
    if not job.get('published'):
     job['keep_result']=False
     job['stop'].set()
 m.cancel_solvers=shutdown
 @m.app.post('/api/solver/jobs/{pid}')
 def start(pid:int,data:dict):
  try: seconds=int(data.get('seconds',60)); workers=int(data.get('workers',4))
  except (ValueError,TypeError): raise HTTPException(422,'Thông số không hợp lệ')
  ids=data.get('class_ids')
  if not 1<=seconds<=900 or not 1<=workers<=min(16,os.cpu_count() or 4): raise HTTPException(422,'Giới hạn thời gian hoặc số luồng không hợp lệ')
  if ids is not None and (not isinstance(ids,list) or any(type(i)!=int for i in ids)): raise HTTPException(422,'Danh sách lớp không hợp lệ')
  with lock:
   if any(j['phase'] in ('building','solving') for j in jobs.values()): raise HTTPException(409,'Đang có lượt xếp TKB')
   while len(jobs)>=10: jobs.pop(next(iter(jobs)))
   m.activity_gate.start_solver()
   jid=uuid.uuid4().hex; job={'phase':'building','stop':threading.Event(),'started':time.monotonic(),'solutions':0,'publish_lock':threading.Lock()}; jobs[jid]=job
  def work():
   try:
    result=execute_snapshot(m,pid,seconds,ids,workers,data.get('hint_id'),bool(data.get('keep')),job,data.get('session_scope','both'),data.get('base_run_id'))
    job.update(result=result,phase='done')
   except Exception as e: job.update(error=str(e.detail if isinstance(e,HTTPException) else e),phase='error')
   finally: m.activity_gate.finish_solver()
  try: threading.Thread(target=work,daemon=True).start()
  except BaseException:
   with lock: jobs.pop(jid,None)
   m.activity_gate.finish_solver()
   raise
  return {'id':jid}
 @m.app.get('/api/solver/jobs/status/{jid}')
 def progress(jid:str):
  j=jobs.get(jid)
  if not j: raise HTTPException(404,'Không tìm thấy lượt xếp')
  return {**{k:v for k,v in j.copy().items() if k not in ('stop','started','publish_lock','published')},'elapsed':time.monotonic()-j['started'],'stopping':j['stop'].is_set()}
 @m.app.post('/api/solver/jobs/stop/{jid}')
 def stop(jid:str, keep_result:bool=False):
  j=jobs.get(jid)
  if not j: raise HTTPException(404,'Không tìm thấy lượt xếp')
  with j['publish_lock']:
   if j.get('published') or j['phase'] in ('done','error'): return {'ok':False}
   if keep_result:
    if j['stop'].is_set() or j['phase']!='solving' or not j.get('solutions'): raise HTTPException(409,'Chưa có lời giải khả thi hoặc lượt xếp đang dừng')
   j['keep_result']=keep_result
   j['stop'].set()
  return {'ok':True}

 @m.app.post('/api/solver/run/{pid}')
 def run(pid:int, data:dict):
  try: seconds=int(data.get('seconds',60))
  except (ValueError,TypeError): raise HTTPException(422,'Thời gian không hợp lệ')
  if not 1<=seconds<=900: raise HTTPException(422,'Thời gian từ 1 đến 900 giây')
  ids=data.get('class_ids')
  if ids is not None and (not isinstance(ids,list) or any(type(i)!=int for i in ids)): raise HTTPException(422,'Danh sách lớp không hợp lệ')
  with lock:
   m.activity_gate.start_solver()
   jid=uuid.uuid4().hex
   job={'stop':threading.Event(),'publish_lock':threading.Lock()}
   direct_jobs[jid]=job
  try:
   return execute_snapshot(m,pid,seconds,ids,job=job,session_scope=data.get('session_scope','both'),base_run_id=data.get('base_run_id'))
  except ImportError: raise HTTPException(503,'Chưa cài OR-Tools trong môi trường Backend')
  finally:
   with lock: direct_jobs.pop(jid,None)
   m.activity_gate.finish_solver()
 @m.app.get('/api/solver/history/{pid}')
 def history(pid:int):
  with m.db() as c:
   if not c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone(): return []
   out=[]
   for r in c.execute('SELECT * FROM solver_runs WHERE project_id=? ORDER BY created DESC',(pid,)):
    try: d=json.loads(r['result'])
    except (ValueError,TypeError): d={}
    out.append(dict(id=r['id'],created=r['created'],name=d.get('name') or 'TKB '+r['created'][:19].replace('T',' '),status=d.get('status','Không đọc được'),count=len(d.get('rows',[])),class_ids=d.get('class_ids'),session_scope=d.get('session_scope','both')))
   return out
 @m.app.get('/api/solver/result/{rid}')
 def result(rid:str):
  with m.db() as c:
   if not c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone(): raise HTTPException(404,'Chưa có kết quả')
   r=c.execute('SELECT result FROM solver_runs WHERE id=?',(rid,)).fetchone()
   if not r: raise HTTPException(404,'Không tìm thấy kết quả')
   return json.loads(r[0])

 @m.app.put('/api/solver/history/{pid}/{rid}')
 def rename(pid:int,rid:str,data:dict):
  name=str(data.get('name') or '').strip()
  if not name or len(name)>150: raise HTTPException(422,'Tên phiên bản phải có từ 1 đến 150 ký tự')
  with m.db() as c:
   c.execute('BEGIN IMMEDIATE')
   if not c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone(): raise HTTPException(404,'Chưa có lịch sử')
   r=c.execute('SELECT result FROM solver_runs WHERE id=? AND project_id=?',(rid,pid)).fetchone()
   if not r: raise HTTPException(404,'Không tìm thấy phiên bản')
   d=json.loads(r[0]); d['name']=name
   c.execute('UPDATE solver_runs SET result=? WHERE id=? AND project_id=?',(json.dumps(d,ensure_ascii=False),rid,pid))
   return {'ok':True}
 @m.app.delete('/api/solver/history/{pid}/{rid}')
 def delete_version(pid:int,rid:str,confirm:bool=False):
  if not confirm: raise HTTPException(422,'Cần xác nhận xóa')
  with m.db() as c:
   c.execute('BEGIN IMMEDIATE')
   if not c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone(): raise HTTPException(404,'Chưa có lịch sử')
   if not c.execute('DELETE FROM solver_runs WHERE id=? AND project_id=?',(rid,pid)).rowcount: raise HTTPException(404,'Không tìm thấy phiên bản')
   return {'ok':True}
 @m.app.delete('/api/solver/history/{pid}')
 def delete_history(pid:int,confirm:bool=False,all_projects:bool=False):
  if not confirm: raise HTTPException(422,'Cần xác nhận xóa tất cả')
  with m.db() as c:
   c.execute('BEGIN IMMEDIATE')
   if not c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone(): return {'deleted':0}
   n=(c.execute('DELETE FROM solver_runs') if all_projects else c.execute('DELETE FROM solver_runs WHERE project_id=?',(pid,))).rowcount
   return {'deleted':n}
