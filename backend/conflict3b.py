"""Read-only explanations and necessary bounds for the current solver model."""
from collections import defaultdict


def slot_label(s):
    return f'Thứ {s["day"]}, {s["session"]}, tiết {s["period"]}'


def fixed_reasons(aa, units, candidates, slots, sid, rules, occupied, names):
    if sid not in slots:
        return ['Vị trí ngoài khung giờ đang xếp hoặc không sử dụng']
    s = slots[sid]
    reasons = []
    for u in candidates:
        for i in units[u]:
            a = aa[i]
            cl = names['classes'].get(a['class_id'], a['class_id'])
            if (a['class_id'], sid) in occupied:
                reasons.append(f'Lớp {cl}: hoạt động ngoài giờ dạy chiếm chỗ')
            if a['session'] not in ('Cả hai', s['session']):
                reasons.append(f'Lớp {cl}: không đúng buổi phân công')
            if s['activity'] and s['activity'] not in ('Linh hoạt', a['activity']):
                reasons.append(f'Lớp {cl}: loại hình hoạt động không phù hợp')
            for table, key, kind, label in [('teacher_rules','teacher_id','teachers','Giáo viên'),('class_rules','class_id','classes','Lớp'),('subject_rules','subject_id','subjects','Môn'),('room_rules','room_id','rooms','Phòng')]:
                if a[key] is not None and any(r['kind']=='Cấm tiết' and r['target_id']==a[key] and r['slot_id']==sid for r in rules[table]):
                    reasons.append(f'{label} {names[kind].get(a[key],a[key])}: Cấm tiết')
    if not reasons:
        reasons.append('Không có đơn vị phân công phù hợp hoặc không đủ cụm C1–C3')
    return [slot_label(s)] + list(dict.fromkeys(reasons))


def pair_issues(slots, aa, units, counts, domains, doubles, names):
    # Solver permits at most one pair per class/subject/day, within one unit.
    by = defaultdict(set)
    for u, ids in enumerate(units):
        for i in ids:
            a = aa[i]
            if a['session']=='Sáng' and a['activity']=='Chính khóa' and doubles.get(a['subject_id'],0):
                by[a['class_id'],a['subject_id']].add(u)
    issues = []
    for (cl, subject), us in by.items():
        days = set()
        budget = 0
        for u in us:
            if counts[u]<2:
                continue
            positions = {(slots[s]['day'],slots[s]['period']) for s in domains[u] if slots[s]['session']=='Sáng'}
            days.update(d for d,p in positions if (d,p+1) in positions)
            budget += counts[u]//2
        cap = min(len(days),budget)
        required = doubles[subject]
        if cap<required:
            issues.append(f'Lớp {names["classes"].get(cl,cl)} – Môn {names["subjects"].get(subject,subject)}: yêu cầu {required} cặp tiết kép, tối đa {cap} cặp theo {len(days)} ngày có vị trí liền kề và {budget} cặp từ phân công. Rà soát tiết cấm, hoạt động và số cặp yêu cầu.')
    return issues
