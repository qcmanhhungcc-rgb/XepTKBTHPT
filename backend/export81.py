import io,re,json
from copy import copy
from pathlib import Path
from openpyxl import load_workbook
from collections import defaultdict
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font,Alignment,PatternFill,Border,Side
from openpyxl.utils import get_column_letter
from export80 import build
from export84 import settings,apply
from timetable_display import homerooms,matrix_borders

OPTIONS={'pcgd','lop_s','lop_c','lop_sc','gv_s','gv_c','gv_sc','to_s','to_c','to_sc','vnedu','stats','groups'}
ALIASES={'Toán':'Toán học','Văn':'Ngữ văn','Lý':'Vật lí','Lí':'Vật lí','Hóa':'Hóa học','Hoá':'Hóa học','Sinh':'Sinh học','Tin':'Tin học','Sử':'Lịch sử','Địa':'Địa lí','NN':'Ngoại ngữ','Anh':'Ngoại ngữ','GDTC':'Giáo dục thể chất','GDQP':'Giáo dục quốc phòng và an ninh','KTPL':'Giáo dục kinh tế và pháp luật','GDKT&PL':'Giáo dục kinh tế và pháp luật','HĐTN':'Hoạt động trải nghiệm, hướng nghiệp','GDĐP':'Giáo dục địa phương'}
def group_by_main_subject(ids, teachers, subjects):
 # Catalog is displayed in ascending ID order. Stable sort preserves teacher order within each subject.
 rank = {sid: i for i, sid in enumerate(sorted(subjects))}
 return sorted(ids, key=lambda tid: rank.get(teachers[tid].get('subject_id'), len(rank)))

def generate(c,pid,rid,selected,title='',effective='',teacher_ids='',standalone=False, class_map=None, presentation=None):
 if not selected or not selected<=OPTIONS: raise HTTPException(422,'Chọn ít nhất một mẫu hợp lệ')
 class_map=class_map or {}
 p=c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()
 if not p: raise HTTPException(404,'Không tìm thấy phương án')
 data=build(c,pid,rid,layout='vnedu',title=title,effective=effective)
 maps={k:{r['id']:dict(r) for r in c.execute('SELECT * FROM '+k)} for k in ('classes','teachers','subjects','departments','slots','terms','years','schools')}
 term=maps['terms'][p['term_id']]; year=maps['years'][term['year_id']]; school=maps['schools'][year['school_id']]
 teachers=maps['teachers']; classes=maps['classes']; subjects=maps['subjects']; deps=maps['departments']; rank={int(x):i for i,x in enumerate(teacher_ids.split(',')) if x.isdigit()}; tids=sorted(teachers,key=lambda x:(rank.get(x,10**9),x)); cids=sorted(classes,key=lambda x:[int(v) if v.isdigit() else v for v in re.split(r'(\d+)',classes[x]['name'])]); short=lambda t:t.get('short_name') or t['name']; subshort=lambda s:s.get('short_name') or s['name']
 run=json.loads(c.execute('SELECT result FROM solver_runs WHERE id=? AND project_id=?',(rid,pid)).fetchone()[0]); ass={r['id']:dict(r) for r in c.execute('SELECT a.*,p.term_id,p.class_id,p.subject_id,p.activity,p.session FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE p.term_id=?',(p['term_id'],))}; idx=defaultdict(list); vn=defaultdict(list); warnings=list(data['warnings']); days=sorted({s['day'] for s in maps['slots'].values() if s['term_id']==p['term_id'] and s['activity']!='Không sử dụng'})
 scope=run.get('session_scope','both')
 allowed={'morning':{'s'},'afternoon':{'c'}}.get(scope,{'s','c','sc'})
 if any(k.rsplit('_',1)[-1] not in allowed for k in selected-{'pcgd','vnedu','stats','groups'}):raise HTTPException(422,'Mẫu xuất không phù hợp phạm vi phiên bản TKB đã lưu.')
 if not run.get('rows'):raise HTTPException(422,'Phiên bản chưa có tiết đã xếp.')
 from group_report956 import valid_groups
 valid=valid_groups(c,p['term_id'],run); merged=defaultdict(list)
 for r in run.get('rows',[]):
  a=ass.get(r.get('assignment_id')); s=maps['slots'].get(r.get('slot_id')); ci=r.get('class_id'); ti=r.get('teacher_id'); si=r.get('subject_id')
  if not a or not s or ci not in classes or ti not in teachers or si not in subjects or s['term_id']!=p['term_id'] or s['activity']=='Không sử dụng' or any(a[k]!=r.get(k) for k in ('class_id','teacher_id','subject_id')):continue
  pos=(s['day'],s['session'],s['period']); sub=subjects[si]; idx['lop',ci,*pos].append(subshort(sub)+' - '+short(teachers[ti])); gid=valid.get((r['assignment_id'],s['id'])); name=sub.get('vnedu') or ALIASES.get(subshort(sub)) or sub['name']; vn[class_map.get(str(ci)+':'+a['activity'], classes[ci]['name']),*pos].append(name)
  if gid is None: idx['gv',ti,*pos].append(subshort(sub)+' - '+classes[ci]['name'])
  else: merged[ti,pos,gid,subshort(sub)].append(classes[ci]['name'])
  if not sub.get('vnedu') and 'vnedu' in selected: warnings.append('Kiểm tra tên môn vnEdu: '+name)
 for (ti,pos,gid,sub),names in merged.items(): idx['gv',ti,*pos].append(sub+' - '+'+'.join(dict.fromkeys(names)))
 w=Workbook();w.remove(w.active)
 from activities import scheduled
 activity_colors={}
 for a in scheduled(c,pid,run):
  key=('lop',a['class_id'],a['day'],a['session'],a['period'])
  idx[key].append(a['activity_name']); activity_colors[key]=a['color']
 def sheet(name):
  name=re.sub(r'[\\/*?:\[\]]','_',name)[:31]; base=name; i=2
  while name in w.sheetnames: name=base[:27]+'_'+str(i);i+=1
  return w.create_sheet(name)
 def style(s,header,widths):
  for row in s:
   for cell in row:
    if cell.data_type=='f':cell.data_type='s'
    cell.font=Font(name='Times New Roman',size=11,bold=cell.row<=header,color='FFFFFF' if cell.row==header else '172B42');cell.alignment=Alignment(horizontal='center',vertical='center',wrap_text=True)
    if cell.row==header:cell.fill=PatternFill('solid',fgColor='234F79')
    elif cell.row>header:cell.border=Border(left=Side(style='thin',color='CBD5E1'),right=Side(style='thin',color='CBD5E1'),bottom=Side(style='thin',color='CBD5E1'))
   s.row_dimensions[row[0].row].height=30 if row[0].row>header else 24
  for i,width in enumerate(widths,1):s.column_dimensions[get_column_letter(i)].width=width
  s.freeze_panes='C'+str(header+1);s.print_title_rows='1:'+str(header);s.sheet_properties.pageSetUpPr.fitToPage=True;s.page_setup.orientation='landscape';s.page_setup.paperSize=s.PAPERSIZE_A3;s.page_setup.fitToWidth=1;s.page_setup.fitToHeight=0
 def heading(s,n,caption):
  s.append([school['name']+' | '+year['name']+' | '+term['name']]);s.append([title or caption]);s.append(['Thực hiện từ ngày '+str(effective or p['effective'] or '')]);s.append([None]);
  for r in (1,2,3):s.merge_cells(start_row=r,start_column=1,end_row=r,end_column=n)
 from report83 import build as report_build, KEYS, HEADERS
 report=report_build(c,pid,rid)
 if 'stats' in selected:
  s=sheet('Thong ke tiet day');s.append(HEADERS)
  for r in report['rows']: s.append([r[k] for k in KEYS])
  style(s,1,[25,20,18]+[16]*(len(KEYS)-3))
 if 'groups' in selected:
  from groups953 import rows as group_rows
  s=sheet('Nhom ghep');s.append(['Tên nhóm','Môn','Lớp','Giáo viên','Số buổi KH','Số buổi đã xếp'])
  for g in group_rows(c,p['term_id']):
   s.append([g['name'],subjects[g['subject_id']]['name'], '+'.join(classes[i]['name'] for i in g['members']),teachers[g['teacher_id']]['name'],g['blocks'],sum(v==g['id'] for v in valid.values())//(3*len(g['members']))])
  style(s,1,[30,20,35,25,16,16])
 if 'pcgd' in selected:
  s=sheet('PCGD');heading(s,6,'BẢNG PHÂN CÔNG GIẢNG DẠY');s.append(['TT','Giáo viên','Kiêm nhiệm','CN','Phân công chuyên môn','Số tiết']);
  from afternoon955 import effective_rows
  effective_assignments={a['id']:a for a in effective_rows(c,p['term_id'],ass.values())}
  for i,ti in enumerate(tids,1):
   aa=[a for a in ass.values() if a['teacher_id']==ti]; grouped=defaultdict(set)
   for a in aa:
    if a['class_id'] in classes and a['subject_id'] in subjects:grouped[subshort(subjects[a['subject_id']])+(' [Ngoài KH]' if a['id'] not in effective_assignments else '')].add(classes[a['class_id']]['name'])
   s.append([i,teachers[ti]['name'],teachers[ti].get('position'),' , '.join(classes[x]['name'] for x in cids if classes[x].get('teacher_id')==ti),' + '.join(k+' ('+', '.join(sorted(v))+')' for k,v in grouped.items()),sum(a['periods']*(3 if a['session']=='Chiều' else 1) for a in effective_assignments.values() if a['teacher_id']==ti)])
  style(s,5,[7,27,18,14,85,12]);s.freeze_panes='C6'; apply_sample(s,'PCGD')
 cn=homerooms(c,pid)
 def matrix(kind,ids,suffix,dep=''):
  s=sheet('TKB_'+kind.upper()+'_'+suffix.upper()+('_'+dep if dep else ''));heading(s,2+len(ids),'THỜI KHÓA BIỂU – '+{'s':'BUỔI SÁNG','c':'BUỔI CHIỀU','sc':'SÁNG VÀ CHIỀU'}[suffix]);s.append(['THỨ','TIẾT']+[(classes[i]['name']+('\n('+cn[i]+')' if i in cn else '')) if kind=='lop' else short(teachers[i]) for i in ids]);
  for d in days:
   start=s.max_row+1
   for b in (['Sáng','Chiều'] if suffix=='sc' else ['Sáng' if suffix=='s' else 'Chiều']):
    for n in range(1,6):s.append([d if s.max_row+1==start else None,('S' if b=='Sáng' else 'C')+str(n) if suffix=='sc' else n]+['\n'.join(dict.fromkeys(idx[kind,i,d,b,n])) for i in ids])
   s.merge_cells(start_row=start,start_column=1,end_row=s.max_row,end_column=1)
  style(s,5,[8,8]+[17]*len(ids)); apply_sample(s,'TKB')
  if kind=='lop':
   row=6
   for d in days:
    for b in (['Sáng','Chiều'] if suffix=='sc' else ['Sáng' if suffix=='s' else 'Chiều']):
     for n in range(1,6):
      for col,i in enumerate(ids,3):
       color=activity_colors.get((kind,i,d,b,n),'') or ''
       if re.fullmatch(r'#[0-9a-fA-F]{6}',color): s.cell(row,col).fill=PatternFill('solid',fgColor=color[1:])
      row+=1
 for suffix in ('sc','s','c'):
  if 'lop_'+suffix in selected:matrix('lop',cids,suffix)
  if 'gv_'+suffix in selected:matrix('gv',tids,suffix)
  if 'to_'+suffix in selected:
   for di,dep in deps.items():
    ids=[i for i in tids if teachers[i].get('department_id')==di]
    if ids:matrix('gv',group_by_main_subject(ids,teachers,subjects),suffix,dep['name'])
   ids=[i for i in tids if teachers[i].get('department_id') not in deps]
   if ids:matrix('gv',group_by_main_subject(ids,teachers,subjects),suffix,'Chưa có tổ')
 if 'vnedu' in selected:
  s=sheet('Sheet1' if standalone else 'TKB_vnedu');s.append(['Lớp học','Buổi','Tiết thứ']+['Thứ '+str(d) for d in range(2,8)]+['Chủ nhật'])
  names=list(dict.fromkeys([classes[ci]['name'] for ci in cids]+[k[0] for k in vn]))
  for ci in names:
   for b in ('Sáng','Chiều'):
    for n in range(1,6):
     vals=[]
     for d in range(2,9):
      v=list(dict.fromkeys(vn[ci,d,b,n]));
      if len(v)>1:raise HTTPException(409,'Trùng môn tại '+ci+' '+str(d)+' '+b+' '+str(n))
      vals.append(v[0] if v else None)
     s.append([ci,'S' if b=='Sáng' else 'C',n]+vals)
  style(s,1,[15,8,10]+[30]*7);s.freeze_panes='D2'
 if warnings and not standalone:
  s=sheet('Cảnh báo');s.append(['Cảnh báo']);
  for v in dict.fromkeys(warnings):s.append([v])
  s.column_dimensions['A'].width=110
 if not w.worksheets:raise HTTPException(422,'Không có sheet để xuất')
 apply(w,presentation or {});
 for sh in w:
  if sh.title.startswith(('TKB_LOP_','TKB_GV_')):matrix_borders(sh,6,2,(presentation or {}).get('border','thin'))
 out=io.BytesIO();w.save(out);out.seek(0);return out

def install(m):
 @m.app.get('/api/output-bundle/{pid}/{rid}')
 def bundle(pid:int,rid:str,sheets:str,title:str='',effective:str='',teacher_ids:str='',standalone:bool=False,format:str='xlsx',mapping:str='{}',presentation:str='{}'):
  selected={'vnedu'} if standalone else set(sheets.split(','));
  try:
   class_map=json.loads(mapping)
   if not isinstance(class_map,dict) or any(not isinstance(v,str) or not v.strip() for v in class_map.values()):raise ValueError()
  except (ValueError,TypeError):raise HTTPException(422,'Ánh xạ lớp không hợp lệ')
  with m.db() as c:out=generate(c,pid,rid,selected,title,effective,teacher_ids,standalone,class_map,settings(presentation))
  if format=='xls':
   if not standalone:raise HTTPException(422,'Chỉ xuất XLS riêng vnEdu')
   out=legacy_xls(out)
   return StreamingResponse(out,media_type='application/vnd.ms-excel',headers={'Content-Disposition':'attachment; filename=TKB_vnedu.xls'})
  return StreamingResponse(out,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename='+('TKB_vnedu.xlsx' if standalone else 'TKB_tong_hop.xlsx')})


def apply_sample(s,kind):
 ref=load_workbook(Path(__file__).with_name('export82_styles.xlsx'))[kind]
 n=s.max_column
 if kind=='TKB':
  school,title,date=[s.cell(i,1).value for i in (1,2,3)]
  for rg in list(s.merged_cells.ranges):
   if rg.min_row<=3:s.unmerge_cells(str(rg))
  for i in (1,2,3):s.cell(i,1).value=None
  left=min(5,max(1,n//2));s.cell(1,1).value=school.replace(' | ','\n');s.merge_cells(start_row=1,start_column=1,end_row=3,end_column=left)
  for i,value in enumerate((title.split(' – ')[0],title.split(' – ')[-1],date),1):
   s.cell(i,left+1).value=value
   if left+1<n:s.merge_cells(start_row=i,start_column=left+1,end_row=i,end_column=n)
  for row in s:
   for cell in row:
    r,c=cell.row,cell.column
    if r<=3: src=ref.cell(r,1 if c<=left else 6)
    elif r==5:src=ref.cell(5,min(c,3))
    elif r>=6:
     period=s.cell(r,2).value; first=period in (1,'S1','C1'); last=period in (5,'S5','C5');src=ref.cell(6 if first else 10 if last else 7,min(c,3))
    else:continue
    cell._style=copy(src._style) if False else cell._style
    for attr in ('font','fill','border','alignment','number_format','protection'):setattr(cell,attr,copy(getattr(src,attr)))
   s.row_dimensions[row[0].row].height=ref.row_dimensions[min(row[0].row,7)].height or 18
  for c in range(1,n+1):s.column_dimensions[get_column_letter(c)].width=5 if c<=2 else 12.1
  s.row_dimensions[5].height=32
 else:
  for row in s:
   if row[0].row<5:continue
   for cell in row:
    src=ref.cell(4 if cell.row==5 else 5,cell.column)
    for attr in ('font','fill','border','alignment','number_format','protection'):setattr(cell,attr,copy(getattr(src,attr)))
  for c,width in enumerate([4.6,23.6,17.6,7.6,73.6,7],1):s.column_dimensions[get_column_letter(c)].width=width
 s.sheet_view.showGridLines=False
 s.print_area=f'A1:{get_column_letter(n)}{s.max_row}'

def legacy_xls(out):
 try:import xlwt
 except ImportError:raise HTTPException(503,'Cần cài xlwt: ./.venv/bin/python -m pip install xlwt')
 source=load_workbook(out);book=xlwt.Workbook();sheet=book.add_sheet('Sheet1');head=xlwt.easyxf('font: bold on; align: horiz center;');normal=xlwt.easyxf('align: vert center, wrap on;')
 for r,row in enumerate(source['Sheet1'].values):
  if r>=65536:raise HTTPException(422,'Vượt giới hạn số hàng XLS')
  for c,value in enumerate(row):
   if value is not None:sheet.write(r,c,value,head if r==0 else normal)
 for c in range(10):sheet.col(c).width=256*(15 if c<3 else 30)
 result=io.BytesIO();book.save(result);result.seek(0);return result
