from fastapi import HTTPException

def register(m):
 f=m.f
 m.SCHEMA['activities']=('Hoạt động ngoài giảng dạy',{'code':f('Mã hoạt động'),'name':f('Tên hoạt động'),'symbol':f('Ký hiệu',required=False),'color':f('Màu sắc','color')})
 m.SCHEMA['class_activities']=('Lịch hoạt động của lớp',{'code':f('Mã lịch'),'name':f('Tên lịch'),'project_id':f('Phương án','ref',True,'projects'),'class_id':f('Lớp','ref',True,'classes'),'activity_id':f('Hoạt động','ref',True,'activities'),'slot_id':f('Vị trí','ref',True,'slots'),'note':f('Ghi chú',required=False)})

def validate(c,t,d,id=None):
 if t=='class_activities':
  if not c.execute('SELECT 1 FROM projects p JOIN slots s ON s.term_id=p.term_id WHERE p.id=? AND s.id=?',(d['project_id'],d['slot_id'])).fetchone(): raise HTTPException(422,'Vị trí không thuộc học kỳ của phương án')
  if c.execute('SELECT 1 FROM fixed_lessons f JOIN assignments a ON a.id=f.assignment_id JOIN plans p ON p.id=a.plan_id WHERE f.project_id=? AND f.slot_id=? AND p.class_id=?',(d['project_id'],d['slot_id'],d['class_id'])).fetchone(): raise HTTPException(422,'Trùng tiết giảng dạy cố định')
 if t=='fixed_lessons':
  if c.execute('SELECT 1 FROM class_activities x JOIN assignments a ON a.id=? JOIN plans p ON p.id=a.plan_id WHERE x.class_id=p.class_id AND x.project_id=? AND x.slot_id=?',(d['assignment_id'],d['project_id'],d['slot_id'])).fetchone(): raise HTTPException(422,'Lớp đã có hoạt động tại vị trí này')
