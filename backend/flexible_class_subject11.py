"""Hard class and per-class subject limits, in actual periods."""
from collections import defaultdict
from class_limits import LIMITS as CLASS_LIMITS
from subject_limits import LIMITS as SUBJECT_LIMITS


def add_class_subject(model, variables, data, adapted, rules):
    configs = defaultdict(dict)
    for r in rules:
        if r['source'] in ('class_limits', 'subject_limits'):
            configs[r['source'], r['target_id']][r['rule']] = r['config']['value']
    if not configs:
        return
    slots = {s['id']: s for s in data['slots']}
    groups = defaultdict(dict)
    for sid, s in slots.items():
        groups[s['day'], s['session']][s['period']] = sid
    aa = {a['assignment_id']: a for a in data['assignments']}
    pp = {p['plan_id']: p for p in data['plans']}
    members = [{(pp[aa[a]['plan_id']]['class_id'], pp[aa[a]['plan_id']]['subject_id'])
                for a in u['assignment_ids']} for u in data['units']]
    classes = {cl for pairs in members for cl, sub in pairs}
    occupied = {(r['original']['class_id'], r['original']['slot_id'])
                for r in rules if r['source'] == 'class_activities'}
    cv, sv = defaultdict(list), defaultdict(list)
    for c, v in zip(adapted['candidates'], variables):
        for cl, sub in members[c.unit]:
            for sid in c.slots:
                sv[cl, sub, sid].append(v)
        for cl in {cl for cl, sub in members[c.unit]}:
            for sid in c.slots:
                cv[cl, sid].append(v)
    def active(vs):
        b = model.NewBoolVar('cs_active')
        model.AddMaxEquality(b, list(vs) or [0])
        return b
    def upper(cfg, key, expr):
        if key in cfg: model.Add(expr <= cfg[key])
    def lower(cfg, key, expr):
        if key in cfg: model.Add(expr >= cfg[key])
    for cl in classes:
        cfg = configs.get(('class_limits', cl), {})
        if not cfg: continue
        days, ons, gaps = defaultdict(list), [], []
        for (day, session), pos in groups.items():
            vs = []
            for n in range(min(pos), max(pos)+1):
                sid = pos.get(n)
                v = model.NewBoolVar('class_period')
                model.Add(v == (1 if (cl, sid) in occupied else sum(cv[cl, sid])))
                vs.append(v)
            on = active(vs); ons.append(on); days[day].append((on, sum(vs)))
            upper(cfg, 'max_session', sum(vs))
            if 'min_session' in cfg: model.Add(sum(vs) >= cfg['min_session']*on)
            if 'start_first' in cfg: model.Add(on == (vs[0] if min(pos)==1 else 0))
            if 'max_run' in cfg:
                n = cfg['max_run']+1
                for j in range(len(vs)-n+1): upper(cfg, 'max_run', sum(vs[j:j+n]))
            gs = []
            if any(k in cfg for k in ('no_gap','max_gap_session','max_gap_week')):
                for j in range(1,len(vs)-1):
                    a,b = active(vs[:j]),active(vs[j+1:]); g=model.NewBoolVar('class_gap')
                    model.Add(g<=a); model.Add(g<=b); model.Add(g<=1-vs[j]); model.Add(g>=a+b-vs[j]-1); gs.append(g)
                if 'no_gap' in cfg: model.Add(sum(gs)==0)
                upper(cfg,'max_gap_session',sum(gs)); gaps.extend(gs)
        lower(cfg,'min_sessions',sum(ons)); upper(cfg,'max_sessions',sum(ons)); upper(cfg,'max_gap_week',sum(gaps))
        for entries in days.values(): upper(cfg,'max_day',sum(n for _,n in entries))
        upper(cfg,'max_days',sum(active([a for a,_ in e]) for e in days.values()))
    for cl, sub in set().union(*members):
        cfg = configs.get(('subject_limits',sub),{})
        if not cfg: continue
        days = defaultdict(list)
        for (day,session),pos in groups.items():
            vs = [v for sid in pos.values() for v in sv[cl,sub,sid]]
            upper(cfg,'max_session',sum(vs)); days[day].extend(vs)
        ons = {}
        for day,vs in days.items():
            upper(cfg,'max_day',sum(vs)); ons[day]=active(vs)
        lower(cfg,'min_days',sum(ons.values())); upper(cfg,'max_days',sum(ons.values()))
        for day,a in ons.items():
            for other,b in ons.items():
                if 0 < other-day < cfg.get('min_distance',0): model.Add(a+b<=1)
