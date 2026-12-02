"""Snapshot comparison of class-period rows, before publication."""
from fastapi import HTTPException


def compare(base, rows, slots, ids, scope):
    def index(items):
        return {(r['assignment_id'], r['slot_id']): r for r in items}
    old, new = index(base['rows']), index(rows)
    def signature(r):
        return tuple(r.get(k) for k in ('class_id','subject_id','teacher_id','room_id'))
    def outside_class(r):
        return ids is not None and r['class_id'] not in ids
    def outside_session(r):
        return scope != 'both' and slots[r['slot_id']]['session'] != {'morning':'Sáng','afternoon':'Chiều'}[scope]
    def check(predicate):
        a = {k:signature(r) for k,r in old.items() if predicate(r)}
        b = {k:signature(r) for k,r in new.items() if predicate(r)}
        return {'required':len(a),'passed':a == b}
    locks = {tuple(k) for k in base.get('manual_locks',[])}
    checks = {'classes':check(outside_class),'sessions':check(outside_session),
              'outside':check(lambda r:outside_class(r) or outside_session(r)),
              'locks':{'required':len(locks),'passed':all(k in old and k in new and signature(old[k])==signature(new[k]) for k in locks)}}
    if not all(c['passed'] for c in checks.values()):
        raise HTTPException(422,'Kiểm chứng bảo toàn thất bại; không lưu TKB')
    same = {k for k in old.keys() & new.keys() if signature(old[k])==signature(new[k])}
    # Report removed/added positions independently: repeated lessons have no unique occurrence ID.
    return {'checks':checks,'unchanged':len(same),'old_count':len(old),'new_count':len(new),
            'removed':[old[k] for k in sorted(old.keys()-same)],'added':[new[k] for k in sorted(new.keys()-same)]}
