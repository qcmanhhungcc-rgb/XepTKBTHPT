"""Conservative capacity certificates using the solver's eligible domains.
Relax all cross-resource coupling; failure of this relaxation proves conflict.
"""
from collections import defaultdict


def teacher_capacity(slots, domains, demands, config):
    hard = {k: r['value'] for k, r in config.items() if r.get('mode') == 'hard'}
    groups = defaultdict(set)
    for sid in domains:
        s = slots[sid]
        groups[s['day'], s['session']].add(s['period'])
    # State: morning periods, afternoon periods, active sessions, active days.
    states = {(0, 0, 0, 0)}
    for day in sorted({d for d, _ in groups}):
        options = []
        for session in ('Sáng', 'Chiều'):
            positions = groups[day, session]
            cap = min(len(positions), hard.get('max_session', 10))
            step = 3 if session == 'Chiều' else 1
            options.append([0] + [n for n in range(step, cap+1, step)
                                  if n >= hard.get('min_session', 1)])
        next_states = set()
        for m, a, b, d in states:
            for x in options[0]:
                for y in options[1]:
                    state = (m+x, a+y, b+bool(x)+bool(y), d+bool(x+y))
                    if (x+y <= hard.get('max_day', 20) and state[0] <= demands[0]
                        and state[1] <= demands[1] and state[2] <= hard.get('max_sessions', 14)
                        and state[3] <= hard.get('max_days', 7)):
                        next_states.add(state)
        states = next_states
    return any((m,a)==demands for m,a,_,_ in states)


LABELS = {'max_session':'tối đa tiết/buổi','min_session':'tối thiểu tiết/buổi',
          'max_day':'tối đa tiết/ngày','max_sessions':'tối đa buổi/tuần','max_days':'tối đa ngày/tuần'}


def minimal_conflict(slots, domains, demand, config):
    """Deletion-minimal hard-rule conflict in the relaxed capacity model."""
    core = {k:r for k,r in config.items() if k in LABELS and r.get('mode')=='hard'}
    if teacher_capacity(slots, domains, demand, core):
        return None
    for key in list(core):
        trial = {k:r for k,r in core.items() if k != key}
        if not teacher_capacity(slots, domains, demand, trial):
            core = trial
    return core


def teacher_issues(slots, aa, units, counts, domains, configs, names):
    by = defaultdict(list)
    for u, ids in enumerate(units):
        for tid in {aa[i]['teacher_id'] for i in ids}:
            by[tid].append(u)
    issues = []
    for tid, us in by.items():
        cfg = {k:r for k,r in configs.get(tid, {}).items() if k in LABELS and r.get('mode')=='hard'}
        if not cfg or any(aa[units[u][0]]['session'] not in ('Sáng','Chiều') for u in us):
            continue
        demand = tuple(sum(counts[u] for u in us if aa[units[u][0]]['session']==s) for s in ('Sáng','Chiều'))
        union = set().union(*(domains[u] for u in us))
        if teacher_capacity(slots, union, demand, cfg):
            continue
        fixes = [LABELS[k] for k in cfg if teacher_capacity(slots, union, demand, {j:r for j,r in cfg.items() if j!=k})]
        core = minimal_conflict(slots, union, demand, cfg)
        rules = ', '.join(f'{LABELS[k]} = {r["value"]}' for k,r in core.items())
        evidence = ('Nhóm giới hạn xung đột tối giản trong kiểm tra sức chứa: '+rules if core else 'Ngay cả khi bỏ các giới hạn tải dạy, vị trí khả dụng vẫn không đủ.')
        hint = ('Thử rà soát '+', '.join(fixes)+'; bỏ riêng giới hạn này vượt qua kiểm tra sức chứa, chưa đảm bảo toàn trường có nghiệm.' if fixes else 'Rà soát kết hợp các giới hạn và mở thêm vị trí khả dụng.')
        issues.append(f'Giáo viên {names.get(tid,tid)}: cần {demand[0]} tiết sáng, {demand[1]} tiết chiều; không thể phân bố trong {len(union)} vị trí khả dụng với cấu hình hiện tại. {evidence}. {hint}')
    return issues


def subject_issues(slots, aa, units, counts, domains, doubles, names):
    by = defaultdict(set)
    for u, ids in enumerate(units):
        for i in ids:
            a = aa[i]
            if a['session']=='Sáng':
                by[a['class_id'],a['subject_id']].add(u)
    issues = []
    for (cl, subject), us in by.items():
        n = sum(counts[u] for u in us)
        days = {slots[s]['day'] for u in us for s in domains[u] if slots[s]['session']=='Sáng'}
        cap = len(days)+min(len(days),doubles.get(subject,0))
        if n > cap:
            issues.append(f'Lớp {names["classes"].get(cl,cl)} – Môn {names["subjects"].get(subject,subject)}: cần {n} tiết sáng, chỉ có {len(days)} ngày khả dụng và {doubles.get(subject,0)} cặp tiết kép; tối đa {cap} tiết. Rà soát ngày học, tiết cấm và cấu hình tiết kép.')
    return issues
