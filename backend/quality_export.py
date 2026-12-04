"""Export the evaluated report without modifying timetable data."""
import io
from datetime import datetime, timezone
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from fastapi.responses import StreamingResponse


def improvement(before, after):
    return (before-after)/before if before is not None and before > 0 and after is not None else None


def workbook(rows, labels, comparable=None, recommended=()):
    w = Workbook(); w.remove(w.active)
    def sheet(name, headers):
        s = w.create_sheet(name); s.append(headers); return s
    def name(group, key):
        return labels.get(group, {}).get(key, str(key))
    overview = sheet('01_Tong_quan', ['Phương án', 'Chỉ số', 'Giá trị'])
    teachers = sheet('02_Giao_vien', ['Phương án','Giáo viên','Tiết','Ngày','Buổi','Buổi 1 tiết','Mức mong muốn','Buổi vượt','Tiết vượt','Trống','Chênh lệch tải','Phương sai'])
    classes = sheet('03_Lop_hoc', ['Phương án','Lớp','Yêu cầu','Đã xếp','Thiếu','Thừa','Hoạt động','Trống'])
    subjects = sheet('04_Mon_hoc', ['Phương án','Lớp','Môn','Tiết','Ngày','Cặp yêu cầu','Cặp thực tế','Thiếu cặp','Dư cặp','Cụm chiều lỗi'])
    rules = sheet('05_Rang_buoc', ['Phương án','Loại','Đối tượng','Nội dung','Số lượng','Trọng số'])
    comp = sheet('06_So_sanh', ['Phương án','Chỉ số','Giá trị','Chênh lệch','Tỷ lệ giảm','Đề xuất'])
    changes = sheet('07_Thay_doi_GV', ['Phương án','Giáo viên','Trạng thái','Buổi 1 tiết','Buổi vượt','Trống','Chênh lệch tải'])
    metrics = [('single','Buổi 1 tiết'),('overload','Buổi vượt mức'),('missing','Thiếu tiết'),('extra','Thừa tiết'),('missing_pairs','Thiếu cặp kép'),('unexpected_pairs','Dư cặp kép'),('teacher_gaps','Trống GV'),('class_gaps','Trống lớp')]
    def value(r,k):
        if k=='overload' and not r['metrics']['overload_teachers']: return None
        return r.get(k) if k in ('teacher_gaps','class_gaps') else r['metrics'][k]
    for r in rows:
        q=r['quality']; n=r['name']; d=q['dashboard']
        for k,v in [('Mã phương án',r['id']),('Thời điểm đánh giá UTC',datetime.now(timezone.utc).isoformat()),('Cấu hình','Đánh giá theo dữ liệu hiện hành, không phải lịch sử'),('Phạm vi lớp',str(q['scope']) if q['scope'] is not None else 'Toàn trường'),('Buổi',d['session_scope'] or 'both'),('Phạm vi một phần', 'Có' if d['partial'] else 'Không')]: overview.append([n,k,v])
        for k,title in [('expected','Tiết yêu cầu'),('actual','Tiết đã xếp'),('completion_percent','Tỷ lệ số tiết (%)'),('issue_count','Thông báo lỗi'),('active_teachers','GV có lịch'),('active_classes','Lớp có lịch'),('single_sessions','Buổi 1 tiết'),('teacher_gaps','Trống GV'),('class_gaps','Trống lớp'),('activity_periods','Hoạt động'),('fixed_ok','Cố định đạt'),('fixed_total','Cố định yêu cầu'),('missing_pairs','Thiếu cặp kép'),('unexpected_pairs','Dư cặp kép')]: overview.append([n,title,d[k]])
        for t in q['teacher_quality']['teachers']:
            teachers.append([n,name('teachers',t['id'])]+[t.get(k) for k in ('periods','days','sessions','single_sessions','overload_limit','overload_sessions','overload_periods','gaps','daily_range','daily_variance')])
        for t in q['class_quality']['classes']:
            classes.append([n,name('classes',t['id'])]+[t.get(k) for k in ('expected','actual','missing','extra','activity_periods','gaps')])
        for t in q['subject_quality']['subjects']:
            subjects.append([n,name('classes',t['class_id']),name('subjects',t['subject_id'])]+[t.get(k) for k in ('periods','days','required_double_periods','double_periods','missing_double_periods','unexpected_double_periods','invalid_afternoon_blocks')])
        for issue in q['issues']: rules.append([n,'Thông báo lỗi',None,issue])
        for t in q['advanced']['details']: rules.append([n,t['mode'],str(t['group'])+'/'+str(t['id']),t['rule'],t['amount'],t['weight']])
        if comparable is not None:
            for k,title in metrics:
                a,b=value(rows[0],k),value(r,k)
                delta=b-a if comparable and a is not None and b is not None else None
                comp.append([n,title,b,delta,improvement(a,b) if comparable else None,'Có' if r['id'] in recommended else 'Không']); comp.cell(comp.max_row,5).number_format='0.0%'
            for t in r['teacher_changes']:
                changes.append([n,name('teachers',t['id']),{'improved':'Cải thiện','worse':'Giảm chất lượng','mixed':'Tăng và giảm','unchanged':'Không đổi'}[t['status']]]+[t['delta'].get(k) for k in ('single_sessions','overload_sessions','gaps','daily_range')])
    if comparable is None: comp.append(['Chưa so sánh']); changes.append(['Chưa so sánh'])
    elif not comparable: comp.append(['Khác phạm vi: không tính chênh lệch hoặc đề xuất'])
    for s in w:
        s.freeze_panes='A2'; s.auto_filter.ref=s.dimensions
        s.page_setup.orientation='landscape'; s.page_setup.paperSize=s.PAPERSIZE_A4; s.page_setup.fitToWidth=1; s.page_setup.fitToHeight=0; s.sheet_properties.pageSetUpPr.fitToPage=True; s.print_title_rows='1:1'
        for col in s.columns:
            s.column_dimensions[get_column_letter(col[0].column)].width=min(65,max(14,max(len(str(c.value or '')) for c in col)+2))
            for c in col:
                if isinstance(c.value,str): c.data_type='s'
                c.font=Font(name='Times New Roman',size=12,bold=c.row==1,color='FFFFFF' if c.row==1 else '000000')
                c.alignment=Alignment(vertical='top',wrap_text=True)
                if c.row==1: c.fill=PatternFill('solid',fgColor='245B91')
    return w


def response(rows, labels, comparable=None, recommended=()):
    b=io.BytesIO(); workbook(rows,labels,comparable,recommended).save(b); b.seek(0)
    return StreamingResponse(b,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="Bao_cao_chat_luong_TKB.xlsx"'})
