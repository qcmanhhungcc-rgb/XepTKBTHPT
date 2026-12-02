"""Shared rule vocabulary and non-destructive constraint diagnostics."""
from collections import defaultdict
from fastapi import HTTPException

POSITION_MODES = {'Cấm tiết':'hard', 'Hạn chế tiết':'soft', 'Ưu tiên tiết':'soft', 'Bắt buộc dạy':'hard'}
LIMIT_KINDS = ('Tối đa tiết mỗi ngày', 'Tối đa tiết mỗi buổi')
MATRIX_KINDS = dict(zip(('blocked','avoid','prefer','must_teach'), POSITION_MODES))
SOFT_POSITION = frozenset(k for k,v in POSITION_MODES.items() if v == 'soft')

def validate_limits(config, limits, soft):
    for k,r in config.items():
        if k not in limits and k not in soft or not isinstance(r,dict):
            raise HTTPException(422,'Ràng buộc không hợp lệ')
        if r.get('mode') not in ('hard','soft') or k in soft and r['mode']!='soft' or type(r.get('weight'))!=int or not 1<=r['weight']<=100:
            raise HTTPException(422,'Chế độ hoặc trọng số không hợp lệ')
        if k in limits and (type(r.get('value'))!=int or not (0 if k.startswith('max_gap') else 1)<=r['value']<=limits[k]):
            raise HTTPException(422,'Giới hạn không hợp lệ: '+k)

def audit_position(rules, slot_ids=None):
    """Report duplicates without changing their existing objective contribution."""
    issues=[]
    for table, rows in rules.items():
        groups=defaultdict(list)
        for r in rows:
            if r['kind'] not in POSITION_MODES or slot_ids is not None and r['slot_id'] not in slot_ids:
                continue
            groups[r['target_id'],r['slot_id']].append(r)
        for (target,slot), group in groups.items():
            kinds={r['kind'] for r in group}
            label=f'{table} – đối tượng {target}, vị trí {slot}'
            if {'Cấm tiết','Bắt buộc dạy'}<=kinds:
                issues.append(('Lỗi',label+': đồng thời cấm tiết và bắt buộc dạy'))
            if len(group)>len(kinds):
                issues.append(('Cảnh báo',label+': có ràng buộc trùng loại'))
            if {'Hạn chế tiết','Ưu tiên tiết'}<=kinds:
                issues.append(('Cảnh báo',label+': đồng thời hạn chế và ưu tiên tiết'))
            if 'Cấm tiết' in kinds and kinds & SOFT_POSITION:
                issues.append(('Cảnh báo',label+': ưu tiên hoặc hạn chế không có tác dụng tại tiết cấm'))
    return issues
