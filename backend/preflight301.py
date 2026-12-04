from collections import defaultdict
from fastapi import HTTPException
from double_periods import eligible

def build_units(c,term,aa,session_scope="both",selected=None):
 from groups954 import specs, split
 gs=specs(c,term,session_scope,selected)
 units,unit_counts,partial=split(aa,gs); used=set()
 for g in c.execute('SELECT * FROM groups WHERE term_id=?',(term,)):
  members=[r[0] for r in c.execute('SELECT class_id FROM group_members WHERE group_id=?',(g['id'],))]; ids=[]
  if any(i in partial and a['class_id'] in members and a['subject_id']==g['subject_id'] for i,a in aa.items()): raise HTTPException(422,'Nhóm ghép cũ trùng nhóm chiều: '+g['name'])
  if not any(a['class_id'] in members and a['subject_id']==g['subject_id'] and i not in partial for i,a in aa.items()): continue
  if selected is not None and not selected.intersection(members): continue
  if selected is not None and not set(members)<=selected: raise HTTPException(422,'Cần chọn đủ lớp trong nhóm ghép: '+g['name'])
  for cl in members:
   matches=[i for i,a in aa.items() if a['class_id']==cl and a['subject_id']==g['subject_id'] and i not in partial]
   if len(matches)!=1: raise HTTPException(422,'Ghép lớp chưa rõ phân công: '+g['name'])
   ids+=matches
  if len(ids)<2 or used.intersection(ids) or len({tuple(aa[i][k] for k in ('teacher_id','periods','activity','room_id')) for i in ids})!=1: raise HTTPException(422,'Ghép lớp không đồng nhất: '+g['name'])
  used.update(ids); units.append(ids); unit_counts.append(aa[ids[0]]['periods'])
 for i in aa:
  if i not in used and aa[i]['periods']>partial[i]:
   units.append([i]); unit_counts.append(aa[i]['periods']-partial[i])
 return units,unit_counts


def maximum_matching(domains):
    """Upper bound on feasible resource usage; each lesson needs a distinct slot."""
    owners = {}
    def visit(i, seen):
        for sid in sorted(domains[i]):
            if sid in seen:
                continue
            seen.add(sid)
            if sid not in owners or visit(owners[sid], seen):
                owners[sid] = i
                return True
        return False
    return sum(visit(i, set()) for i in range(len(domains)))


def check_units(c,pid,aa,units,counts,slots,rules,occupied,selected=None,session=None,solver_diagnostics=False):
    names = {t:{r['id']:r['name'] for r in c.execute('SELECT id,name FROM '+t)} for t in ('teachers','classes','rooms','subjects')}
    kinds = [('teachers','teacher_id'),('classes','class_id'),('rooms','room_id'),('subjects','subject_id')]
    tables = {'teachers':'teacher_rules','classes':'class_rules','rooms':'room_rules','subjects':'subject_rules'}
    labels = {'teachers':'Giáo viên','classes':'Lớp','rooms':'Phòng','subjects':'Môn'}
    unit_labels = {}; domains = {}; resources = defaultdict(list); errors=[]; index=defaultdict(list)
    for u,ids in enumerate(units):
        a=aa[ids[0]]
        valid={sid for sid,s in slots.items() if all(eligible(aa[i],s,rules,occupied) for i in ids)}
        days=defaultdict(dict)
        for sid in valid:
            s=slots[sid]
            if s['session']=='Chiều': days[s['day']][s['period']]=sid
        complete={d[n] for d in days.values() if {1,2,3}<=d.keys() for n in (1,2,3)}
        valid={sid for sid in valid if slots[sid]['session']!='Chiều'} | complete
        domains[u]=valid
        label=' + '.join(names['classes'].get(aa[i]['class_id'],str(aa[i]['class_id'])) for i in ids)+' – '+names['subjects'].get(a['subject_id'],str(a['subject_id']))+' – '+names['teachers'].get(a['teacher_id'],str(a['teacher_id']))
        unit_labels[u]=label
        if len(valid)<counts[u]: errors.append(f'{label}: cần {counts[u]} tiết, chỉ có {len(valid)} vị trí phù hợp'+(' thuộc cụm C1–C3 đầy đủ' if a['session']=='Chiều' else ''))
        for i in ids: index[i].append(u)
        for t,k in kinds:
            for target in {aa[i][k] for i in ids if aa[i][k] is not None}: resources[t,target].append(u)
    for (t,target),us in resources.items():
        if t=='subjects': continue
        total=sum(counts[u] for u in us)
        label=labels[t]+' '+names[t].get(target,str(target))
        union=set().union(*(domains[u] for u in us))
        n=len(union)
        if total<=n: n=maximum_matching([domains[u] for u in us for _ in range(counts[u])])
        if n<total: errors.append(f'{label}: bố trí tối đa {n}/{total} tiết, thiếu ít nhất {total-n} vị trí. Rà soát tiết cấm, hoạt động chiếm chỗ và khung giờ của các phân công: '+'; '.join(unit_labels[u] for u in us))
        for r in rules[tables[t]]:
            if r['target_id']!=target or r['kind'] not in ('Tối đa tiết mỗi ngày','Tối đa tiết mỗi buổi'): continue
            buckets=defaultdict(int)
            for sid in union:
                s=slots[sid]; buckets[s['day'],s['session'] if r['kind'].endswith('buổi') else '']+=1
            cap=sum(min(v,r['limit_value']) for v in buckets.values())
            if cap<total: errors.append(f'{label}: {r["kind"]} ({r["limit_value"]}) chỉ cho phép tối đa {cap}/{total} tiết')
    forced=defaultdict(set)
    for f in c.execute('SELECT * FROM fixed_lessons WHERE project_id=?',(pid,)):
        aid=f['assignment_id']; sid=f['slot_id']
        if aid not in aa: continue
        candidates=[u for u in index[aid] if sid in domains[u]]
        if not candidates:
            from conflict3b import fixed_reasons
            reasons = fixed_reasons(aa, units, index[aid], slots, sid, rules, occupied, names)
            errors.append('Tiết cố định không phù hợp hoặc bị cấm: '+f['name']+' – '+ '; '.join(unit_labels[u] for u in index[aid])+'. '+ '; '.join(reasons)+'. Rà soát vị trí cố định hoặc ràng buộc liên quan.')
        elif len(candidates)==1:
            u=candidates[0]; forced[u].add(sid)
            if slots[sid]['session']=='Chiều': forced[u].update(v for v in domains[u] if slots[v]['session']=='Chiều' and slots[v]['day']==slots[sid]['day'])
    for u,fs in forced.items():
        if len(fs)>counts[u]: errors.append(f'Phân công {aa[units[u][0]]["code"]}: số tiết cố định vượt nhu cầu')
    for (t,target),us in resources.items():
        if t=='subjects': continue
        seen=defaultdict(list)
        for u in us:
            for sid in sorted(forced[u]):
                seen[sid].append(u)
        for sid, colliding in seen.items():
            if len(colliding)>1:
                from conflict3b import slot_label
                errors.append(f'{labels[t]} {names[t].get(target,str(target))}: trùng vị trí tiết cố định tại {slot_label(slots[sid])}: '+ '; '.join(unit_labels[u] for u in colliding)+'. Đổi vị trí một phân công hoặc phòng nếu phù hợp.')
    for t,k in kinds:
        for r in rules[tables[t]]:
            if r['kind']!='Bắt buộc dạy': continue
            key=(t,r['target_id']); sid=r['slot_id']
            if selected is not None and (key not in resources or t!='classes'): continue
            if session and c.execute('SELECT 1 FROM slots WHERE id=? AND session<>?',(sid,session)).fetchone(): continue
            if not any(sid in domains[u] for u in resources[key]): errors.append(f'{labels[t]} {names[t].get(r["target_id"],str(r["target_id"]))}: không có phân công phù hợp vị trí bắt buộc {sid}')
    if solver_diagnostics:
        from diagnosis100 import subject_issues
        doubles = {r['subject_id']:r['pairs'] for r in c.execute('SELECT * FROM double_period_rules WHERE project_id=? AND enabled=1',(pid,))}
        errors.extend(subject_issues(slots, aa, units, counts, domains, doubles, names))
        from conflict3b import pair_issues
        errors.extend(pair_issues(slots, aa, units, counts, domains, doubles, names))
    if selected is None:
        from diagnosis100 import teacher_issues
        import json
        configs = {r[0]:json.loads(r[1]) for r in c.execute("SELECT teacher_id,config FROM teacher_limits WHERE project_id=?",(pid,))} if c.execute("SELECT 1 FROM sqlite_master WHERE name='teacher_limits'").fetchone() else {}
        errors.extend(teacher_issues(slots, aa, units, counts, domains, configs, names['teachers']))
    return list(dict.fromkeys(errors))
