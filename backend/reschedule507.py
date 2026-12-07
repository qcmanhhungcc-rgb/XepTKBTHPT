"""Preserve the exact assignment/slot set outside a rescheduling scope."""
import json
from fastapi import HTTPException


def load(c, pid, rid, ids, scope):
    if not isinstance(rid, str) or not rid:
        raise HTTPException(422, 'Cần chọn TKB gốc')
    if scope not in ('both', 'morning', 'afternoon') or ids == []:
        raise HTTPException(422, 'Phạm vi xếp lại không hợp lệ')
    old = c.execute('SELECT result FROM solver_runs WHERE id=? AND project_id=?', (rid,pid)).fetchone() if c.execute("SELECT 1 FROM sqlite_master WHERE name='solver_runs'").fetchone() else None
    if not old:
        raise HTTPException(422, 'Không tìm thấy TKB gốc')
    base = json.loads(old[0])
    if base.get('class_ids') is not None or base.get('session_scope','both') != 'both' or base.get('status') not in ('OPTIMAL','FEASIBLE') or base.get('afternoon_unit') != 'block3':
        raise HTTPException(422, 'Cần TKB gốc toàn trường, cả hai buổi, hợp lệ')
    from result_guard943 import validate
    try:
        validate(c,pid,base)
    except HTTPException as exc:
        raise HTTPException(422, "TKB gốc không tương thích với dữ liệu hiện tại; chưa chạy Solver. Hãy chọn TKB gốc hợp lệ hoặc xếp mới theo phạm vi. Chi tiết: " + str(exc.detail)) from exc
    if ids is not None and not set(ids) <= {r['class_id'] for r in base['rows']}:
        raise HTTPException(422, 'Lớp được chọn không có trong TKB gốc')
    return base


def mutable(a, slot, ids, scope):
    return (ids is None or a['class_id'] in ids) and (scope == 'both' or slot['session'] == {'morning':'Sáng','afternoon':'Chiều'}[scope])


def pin(model, x, units, aa, slots, base, ids, scope):
    old = {(r['assignment_id'],r['slot_id']) for r in base['rows']}
    if any(i not in aa or s not in slots for i,s in old):
        raise HTTPException(422, 'TKB gốc không còn phù hợp với phân công hoặc khung thời gian')
    required = {(i,s) for i,s in old if not mutable(aa[i],slots[s],ids,scope)}
    locks = {tuple(k) for k in base.get('manual_locks', [])}
    if not locks <= old:
        raise HTTPException(422, 'Tiết khóa không tồn tại trong TKB gốc')
    covered = set()
    for (u,s),v in x.items():
        for i in units[u]:
            if (i,s) in locks or not mutable(aa[i],slots[s],ids,scope):
                model.Add(v == int((i,s) in old))
                covered.add((i,s))
    if (required | locks)-covered:
        raise HTTPException(422, 'Không thể bảo toàn tiết ngoài phạm vi xếp lại')
    return required


def verify(rows, aa, slots, ids, scope, required):
    actual = {(r['assignment_id'],r['slot_id']) for r in rows if not mutable(aa[r['assignment_id']],slots[r['slot_id']],ids,scope)}
    if actual != required:
        raise HTTPException(422, 'Kết quả thay đổi tiết ngoài phạm vi; không lưu TKB')
