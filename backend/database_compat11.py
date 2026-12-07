"""Read-only legacy projection. Never persist projected quantities into V1.0 tables."""
import json
import sqlite3
from pathlib import Path
from dataclasses import asdict
from afternoon955 import effective
from teaching_unit_engine11 import TeachingUnit, from_legacy, split_shared, integer
from timeframe_engine11 import Timeframe, ACTIVITIES, SESSIONS
from migrations import audit


def preview(path, term_id):
    integer(term_id, 1)
    source = sqlite3.connect(Path(path).resolve(strict=True).as_uri() + '?mode=ro', uri=True)
    snapshot = sqlite3.connect(':memory:')
    try:
        source.backup(snapshot)
        snapshot.row_factory = sqlite3.Row
        snapshot.execute('PRAGMA query_only=ON')
        return _preview(snapshot, term_id)
    finally:
        snapshot.close()
        source.close()


def _preview(c, term):
    report = audit(c)
    if report['errors']:
        raise ValueError('; '.join(report['errors']))
    if not c.execute('SELECT id FROM terms WHERE id=?', (term,)).fetchone():
        raise ValueError('Unknown term')
    errors = []
    warnings = list(report['warnings'])
    plans, assignments, units, groups = [], [], [], []
    def rows(table):
        return [dict(r) for r in c.execute(f'SELECT * FROM {table} WHERE term_id=? ORDER BY id', (term,))]
    slots = rows('slots')
    try:
        Timeframe(term, slots)
    except ValueError as e:
        errors.append(str(e))
    by_id = {}
    for p in rows('plans'):
        try:
            n = integer(p['periods'])
            if p['session'] not in SESSIONS or p['activity'] not in ACTIVITIES:
                raise ValueError('Unsupported legacy session/activity')
            length = 3 if p['session'] == 'Chiều' else 1
            plans.append(dict(p, actual_periods=n*length, block_length=length))
            raw = [dict(a) for a in c.execute('SELECT * FROM assignments WHERE plan_id=? ORDER BY id', (p['id'],))]
            for a in raw:
                integer(a['periods'])
            eff = {a['id']:a['periods'] for a in effective(p, raw)}
            if sum(eff.values()) != n:
                errors.append(f"Plan {p['id']}: assignment total differs from plan")
            for a in raw:
                e = eff.get(a['id'], 0)
                u = from_legacy(dict(a, periods=e, session=p['session'], activity=p['activity']))
                assignments.append(dict(a, effective_legacy_periods=e, actual_periods=u.periods, block_length=length))
                by_id[a['id']] = (p, a, u)
                units.append(u)
        except (ValueError, TypeError, KeyError) as e:
            errors.append(f"Plan {p['id']}: {e}")
    for g in rows('afternoon_groups'):
        try:
            members = json.loads(g['members'])
            if not isinstance(members, list) or len(members)<2 or any(type(i) is not int or i<=0 for i in members) or len(set(members))!=len(members):
                raise ValueError('Invalid members')
            ids = []
            for cl in members:
                matches = [i for i,(p,a,u) in by_id.items() if p['class_id']==cl and p['subject_id']==g['subject_id'] and p['activity']==g['activity'] and p['session']=='Chiều' and a['teacher_id']==g['teacher_id'] and a['room_id']==g['room_id'] and u.periods>0]
                if len(matches)!=1:
                    raise ValueError(f'Class {cl}: missing or ambiguous assignment')
                ids.extend(matches)
            u = TeachingUnit(tuple(ids), g['activity'], 'Chiều', integer(g['blocks'],1)*3, 3, True)
            groups.append(u)
        except (ValueError, TypeError, KeyError) as e:
            errors.append(f"Group {g['id']}: {e}")
    try:
        allocated = split_shared(units, groups)
    except ValueError as e:
        errors.append(str(e))
        allocated = ()
    return dict(format='legacy-preview-v1', source_schema=report['version'], term_id=term,
                ready=not errors, errors=errors, warnings=warnings, plans=plans,
                assignments=assignments, slots=slots, units=[asdict(u) for u in allocated],
                totals=dict(plan_periods=sum(p['actual_periods'] for p in plans),
                            assignment_periods=sum(u.periods for u in units),
                            teacher_periods=None if errors else sum(u.periods for u in allocated)))
