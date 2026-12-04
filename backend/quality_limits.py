from collections import defaultdict, Counter
from itertools import combinations
from teacher_objective100 import daily_balance
import teacher_limits, class_limits, subject_limits, optimization

def assess(c,pid,result,slots,aa,occupied):
    scope=result.get('class_ids'); partial=scope is not None
    groups={k:defaultdict(lambda:defaultdict(set)) for k in ('teacher','class','subject')}
    for a in aa.values():
        for k,i in [('teacher',a['teacher_id']),('class',a['class_id']),('subject',(a['class_id'],a['subject_id']))]: groups[k][i]
    for r in result['rows']:
        a=aa.get(r['assignment_id']); s=slots.get(r['slot_id'])
        if not a or not s: continue
        for k,i in [('teacher',a['teacher_id']),('class',a['class_id']),('subject',(a['class_id'],a['subject_id']))]: groups[k][i][s['day'],s['session']].add(s['period'])
    for cl,sid in occupied:
        if sid in slots and (not partial or cl in scope) and (result.get("session_scope") not in ("morning","afternoon") or slots[sid]["session"]=={"morning":"Sáng","afternoon":"Chiều"}[result["session_scope"]]):
            s=slots[sid]; groups['class'][cl][s['day'],s['session']].add(s['period'])
    profile=optimization.load(c,pid); weights=profile['weights']; details=[]; summaries=[]
    ends=defaultdict(int); starts={}
    for s in slots.values():
        if s['activity']=='Không sử dụng': continue
        key=s['day'],s['session']; ends[key]=max(ends[key],s['period']); starts[key]=min(starts.get(key,s['period']),s['period'])
    for kind,mod in [('teacher',teacher_limits),('class',class_limits),('subject',subject_limits)]:
        configs=mod.load(c,pid)
        for ident,ss in groups[kind].items():
            target=ident[1] if kind=='subject' else ident; cfg=optimization.quality_config(configs.get(target,{}),weights,kind)
            ss={k:p for k,p in ss.items() if p}; days=Counter(); gaps=[]; runs=[]
            for (d,b),p in ss.items():
                days[d]+=len(p); gaps.append(max(p)-min(p)+1-len(p)); run=0; prev=None
                for n in sorted(p):
                    run=run+1 if prev is not None and n==prev+1 else 1; runs.append(run); prev=n
            n=sum(days.values()); summaries.append(dict(group=kind,id=target,class_id=ident[0] if kind=='subject' else None,periods=n,days=len(days),sessions=len(ss),gaps=sum(gaps),single_sessions=sum(len(p)==1 for p in ss.values())))
            def add(key,amount,context=''):
                r=cfg.get(key)
                if not r or amount<=0:return
                weight=r['weight']/10000 if r['mode']=='soft' else r['weight']
                details.append(dict(group=kind,id=target,class_id=ident[0] if kind=='subject' else None,rule=key,mode=r['mode'],amount=amount,weight=weight,context=context))
            def bound(key,values,lower=False):
                if key in cfg:
                    v=cfg[key]['value']; add(key,sum(max(0,v-x if lower else x-v) for x in values))
            bound('max_session',[len(p) for p in ss.values()]); bound('max_day',days.values()); bound('max_days',[len(days)]); bound('max_sessions',[len(ss)]); bound('min_sessions',[len(ss)],True); bound('min_days',[len(days)],True)
            if not partial or kind=='class':bound('min_session',[len(p) for p in ss.values()],True)
            bound('max_gap_session',gaps);bound('max_gap_week',[sum(gaps)]);
            if 'max_run' in cfg:
                limit=cfg['max_run']['value']; add('max_run',sum(1 for run in runs if run>limit))
            add('no_gap',sum(gaps));add('compact',sum(gaps));add('start_first',sum(1 not in p for p in ss.values()));add('early_finish',sum(sum(x-starts.get(k,1) for x in p) for k,p in ss.items()));add('compact_week',len(ss));add('avoid_both',len(ss)-len(days))
            if kind=='teacher' and not partial:
                add('avoid_single',sum(len(p)==1 for p in ss.values())); bound('avoid_overload',[len(p) for p in ss.values()])
            if kind=='subject':
                if 'min_distance' in cfg:add('min_distance',sum(max(0,cfg['min_distance']['value']-(b-a)) for a,b in combinations(sorted(days),2)))
                add('early',sum(sum(x-1 for x in p) for p in ss.values()));add('late',sum(sum(ends.get(k,x)-x for x in p) for k,p in ss.items()));add('spread',sum(max(0,3-(b-a)) for a,b in combinations(sorted(days),2))+3*(n-len(days)))
            elif kind=='teacher':
                if not partial:add('spread',daily_balance(days.values()))
            else:add('spread',sum(abs(a-b) for a,b in combinations(days.values(),2)))
    return dict(details=details,summaries=summaries,profile=profile)
