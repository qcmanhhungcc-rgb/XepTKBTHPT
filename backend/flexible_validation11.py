"""Read-only V2 validation against its retained legacy projection, one snapshot."""
import sqlite3
from collections import Counter
from contextlib import closing
from flexible_repository11 import connect, validate
from database_compat11 import _preview
from teaching_unit_engine11 import TeachingUnit
from timeframe_engine11 import Timeframe


def inspect_database(path):
    report = dict(persisted=False, ready=False, errors=[], warnings=[], terms=[])
    try:
        with closing(connect(path)) as source, closing(sqlite3.connect(':memory:')) as c:
            source.backup(c)
            validate(c)
            c.row_factory = sqlite3.Row
            terms = [r[0] for r in c.execute('SELECT id FROM terms ORDER BY id')]
            # The retained V1 tables are audited using their original schema marker.
            marker = dict(c.execute('SELECT key,value FROM flexible_metadata')).get('legacy_schema')
            if marker not in ('0', '1'): raise ValueError('Invalid legacy schema marker')
            c.execute('PRAGMA user_version='+marker)
            c.execute('PRAGMA query_only=ON')
            for term in terms:
                p = _preview(c, term)
                errors = list(p['errors']); warnings = list(p['warnings'])
                frame = Timeframe(term, p['slots'])
                for table, key, rows in [('plans','plan_id',p['plans']), ('assignments','assignment_id',p['assignments'])]:
                    join = 'JOIN plans p ON p.id=f.plan_id' if table=='plans' else 'JOIN assignments a ON a.id=f.assignment_id JOIN plans p ON p.id=a.plan_id'
                    actual = {r[0]:tuple(r[1:]) for r in c.execute(f'SELECT f.{key},f.actual_periods,f.block_length FROM flexible_{table} f {join} WHERE p.term_id=?',(term,))}
                    expected = {r['id']:(r['actual_periods'],r['block_length']) for r in rows}
                    for i in sorted(actual.keys() | expected.keys()):
                        if actual.get(i)!=expected.get(i): errors.append(f'{table} {i}: legacy projection mismatch')
                def signature(ids, activity, session, periods, length, legacy):
                    return (tuple(sorted(ids)),activity,session,periods,length,legacy)
                expected = Counter(signature(u['assignment_ids'],u['activity'],u['session'],u['periods'],u['block_length'],int(u['legacy_c123'])) for u in p['units'])
                actual = Counter(); shortages=[]
                for u in c.execute('SELECT * FROM flexible_units WHERE term_id=? ORDER BY id',(term,)):
                    ids=tuple(r[0] for r in c.execute('SELECT assignment_id FROM flexible_unit_members WHERE unit_id=?',(u['id'],)))
                    sig=signature(ids,u['activity'],u['session'],u['actual_periods'],u['block_length'],u['legacy_c123']); actual[sig]+=1
                    unit=TeachingUnit(sig[0],sig[1],sig[2],sig[3],sig[4],bool(sig[5]))
                    used=set(); capacity=0
                    for b in unit.candidates(frame):
                        if not used.intersection(b): used.update(b); capacity+=1
                    if capacity<unit.block_count: shortages.append(dict(unit_id=u['id'],required=unit.block_count,capacity=capacity))
                if actual!=expected: errors.append('Teaching units differ from retained legacy projection')
                report['terms'].append(dict(term_id=term,totals=p['totals'],slot_count=len(frame.by_id),unit_count=sum(actual.values()),structural_shortages=shortages,errors=errors,warnings=warnings))
                report['errors'].extend(f'Term {term}: {e}' for e in errors)
                report['warnings'].extend(f'Term {term}: {w}' for w in warnings)
            report['ready']=not report['errors'] and not any(t['structural_shortages'] for t in report['terms'])
    except (ValueError, TypeError, KeyError, sqlite3.Error, OSError) as e:
        report['errors'].append(str(e))
    return report


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('database'); a=p.parse_args()
    r=inspect_database(a.database); print(json.dumps(r,ensure_ascii=False,indent=2)); raise SystemExit(0 if r['ready'] else 1)
