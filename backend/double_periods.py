from fastapi import HTTPException

def register(m):
 f=m.f
 m.SCHEMA['double_period_rules']=('Tiết kép kiểm tra',{'code':f('Mã'),'name':f('Tên'),'project_id':f('Phương án','ref',True,'projects'),'subject_id':f('Môn','ref',True,'subjects'),'pairs':f('Số cặp tiết kép tối thiểu','number'),'enabled':f('Áp dụng','number')})

def validate(c,t,d,id=None):
 if t=='double_period_rules' and (not 1<=d['pairs']<=10 or d['enabled'] not in (0,1)):
  raise HTTPException(422,'Số cặp từ 1 đến 10; áp dụng 0 hoặc 1')

def check(c,project,slots,plans,rules,occupied,issue):
 term=project['term_id']; pid=project['id']
 assignments=list(c.execute('SELECT a.*,p.class_id,p.subject_id,p.session,p.activity FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE p.term_id=?',(term,)))
 from afternoon955 import expanded, effective_rows
 assignments=[expanded(a) for a in effective_rows(c,term,assignments)]
 for teacher in {r['target_id'] for r in rules['teacher_rules'] if r['kind']=='Bắt buộc dạy'}:
  required={r['slot_id'] for r in rules['teacher_rules'] if r['target_id']==teacher and r['kind']=='Bắt buộc dạy'}
  aa=[a for a in assignments if a['teacher_id']==teacher]
  if len(required)>sum(a['periods'] for a in aa): issue('Lỗi',f'Giáo viên ID {teacher}: số ô bắt buộc vượt số tiết phân công')
  for slot in required:
   if not any(s['id']==slot and eligible(a,s,rules,occupied) for s in slots for a in aa): issue('Lỗi',f'Giáo viên ID {teacher}: không có phân công phù hợp ô bắt buộc {slot}')
 for r in c.execute('SELECT * FROM double_period_rules WHERE project_id=? AND enabled=1',(pid,)):
  classes=c.execute('SELECT cl.id,cl.name FROM classes cl JOIN terms t ON t.id=? JOIN years y ON y.id=t.year_id JOIN schools sc ON sc.id=y.school_id WHERE sc.level IS NULL OR cl.level=sc.level',(term,)).fetchall()
  for cl in classes:
   aa=[a for a in assignments if a['class_id']==cl['id'] and a['subject_id']==r['subject_id'] and a['activity']=='Chính khóa' and a['session']!='Chiều']
   if not aa: continue
   n=r['pairs']; label=f"{cl['name']} – {r['name']}"
   if sum(a['periods']//2 for a in aa)<n: issue('Lỗi',f'{label}: thiếu phân công cho {n} cặp tiết kép'); continue
   # Upper bound: maximum disjoint adjacent pairs across eligible slots.
   edges=set()
   for a in aa:
    valid={(s['day'],s['session'],s['period']) for s in slots if s['session']=='Sáng' and eligible(a,s,rules,occupied)}
    edges.update(k for k in valid if (k[0],k[1],k[2]+1) in valid)
   used=set(); count=0
   for day,session,p in sorted(edges):
    k=(day,session,p); nxt=(day,session,p+1)
    if k not in used and nxt not in used: used.update((k,nxt));count+=1
   if count<n: issue('Lỗi',f'{label}: không đủ vị trí liền kề cho {n} cặp')

def eligible(a,s,rules,occupied):
 return (a['class_id'],s['id']) not in occupied and a['session'] in ('Cả hai',s['session']) and s['activity']!='Không sử dụng' and (not s['activity'] or s['activity']=='Linh hoạt' or s['activity']==a['activity']) and not any(r['kind']=='Cấm tiết' and r['target_id']==target and r['slot_id']==s['id'] for table,target in [('teacher_rules',a['teacher_id']),('class_rules',a['class_id']),('subject_rules',a['subject_id']),('room_rules',a['room_id'])] for r in rules[table])
