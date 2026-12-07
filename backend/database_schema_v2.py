"""Offline, copy-only V2 migration. Legacy application must not open the output."""
import argparse
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from database_compat11 import _preview
from migrations import audit

DDL = (
    "CREATE TABLE flexible_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE flexible_plans (plan_id INTEGER PRIMARY KEY REFERENCES plans(id), actual_periods INTEGER NOT NULL CHECK(actual_periods>=0), block_length INTEGER NOT NULL CHECK(block_length BETWEEN 1 AND 5), CHECK(actual_periods%block_length=0))",
    "CREATE TABLE flexible_assignments (assignment_id INTEGER PRIMARY KEY REFERENCES assignments(id), actual_periods INTEGER NOT NULL CHECK(actual_periods>=0), block_length INTEGER NOT NULL CHECK(block_length BETWEEN 1 AND 5), CHECK(actual_periods%block_length=0))",
    "CREATE TABLE flexible_units (id INTEGER PRIMARY KEY, term_id INTEGER NOT NULL REFERENCES terms(id), activity TEXT NOT NULL, session TEXT NOT NULL CHECK(session IN ('Sáng','Chiều','Cả hai')), actual_periods INTEGER NOT NULL CHECK(actual_periods>0), block_length INTEGER NOT NULL CHECK(block_length BETWEEN 1 AND 5), legacy_c123 INTEGER NOT NULL CHECK(legacy_c123 IN (0,1)), CHECK(actual_periods%block_length=0), CHECK(legacy_c123=0 OR (session='Chiều' AND block_length=3)))",
    "CREATE TABLE flexible_unit_members (unit_id INTEGER NOT NULL REFERENCES flexible_units(id), assignment_id INTEGER NOT NULL REFERENCES assignments(id), PRIMARY KEY(unit_id,assignment_id))",
)


def migrate_copy(source, destination):
    source = Path(source).resolve(strict=True)
    destination = Path(destination).resolve()
    if source == destination or destination.exists():
        raise ValueError('Destination must be a new file')
    if any(Path(str(destination)+s).exists() for s in ('-wal','-shm','-journal')):
        raise ValueError('Destination has SQLite sidecars')
    fd, name = tempfile.mkstemp(prefix='.schema-v2-', suffix='.sqlite3', dir=destination.parent)
    os.close(fd)
    tmp = Path(name)
    try:
        with closing(sqlite3.connect(source.as_uri()+'?mode=ro', uri=True)) as src, closing(sqlite3.connect(tmp)) as c:
            src.backup(c)
            c.row_factory = sqlite3.Row
            c.execute('PRAGMA journal_mode=DELETE')
            c.execute('PRAGMA foreign_keys=ON')
            with c:
                c.execute('BEGIN IMMEDIATE')
                report = audit(c)
                if report['errors']:
                    raise ValueError('; '.join(report['errors']))
                terms = [r[0] for r in c.execute('SELECT id FROM terms ORDER BY id')]
                previews = [_preview(c, t) for t in terms]
                for p in previews:
                    if not p['ready']:
                        raise ValueError(f"Term {p['term_id']}: " + '; '.join(p['errors']))
                for sql in DDL:
                    c.execute(sql)
                c.execute("INSERT INTO flexible_metadata VALUES ('quantity_encoding','actual_periods_v2')")
                c.execute("INSERT INTO flexible_metadata VALUES ('legacy_schema',?)", (str(report['version']),))
                for p in previews:
                    c.executemany('INSERT INTO flexible_plans VALUES (?,?,?)', [(r['id'],r['actual_periods'],r['block_length']) for r in p['plans']])
                    c.executemany('INSERT INTO flexible_assignments VALUES (?,?,?)', [(r['id'],r['actual_periods'],r['block_length']) for r in p['assignments']])
                    for u in p['units']:
                        uid = c.execute('INSERT INTO flexible_units(term_id,activity,session,actual_periods,block_length,legacy_c123) VALUES (?,?,?,?,?,?)', (p['term_id'],u['activity'],u['session'],u['periods'],u['block_length'],int(u['legacy_c123']))).lastrowid
                        c.executemany('INSERT INTO flexible_unit_members VALUES (?,?)', [(uid,i) for i in u['assignment_ids']])
                for legacy, flexible in [('plans','flexible_plans'),('assignments','flexible_assignments')]:
                    if c.execute(f'SELECT count(*) FROM {legacy}').fetchone()[0] != c.execute(f'SELECT count(*) FROM {flexible}').fetchone()[0]:
                        raise ValueError('Unprojected legacy rows: '+legacy)
                if c.execute('''SELECT a.assignment_id FROM flexible_assignments a LEFT JOIN flexible_unit_members m ON m.assignment_id=a.assignment_id LEFT JOIN flexible_units u ON u.id=m.unit_id GROUP BY a.assignment_id HAVING a.actual_periods != COALESCE(SUM(u.actual_periods),0)''').fetchone():
                    raise ValueError('Assignment conservation failed')
                if c.execute('PRAGMA foreign_key_check').fetchone() or [r[0] for r in c.execute('PRAGMA integrity_check')] != ['ok']:
                    raise ValueError('V2 integrity check failed')
                c.execute('PRAGMA user_version=2')
            result = dict(version=2, terms=len(terms), warnings=report['warnings'], totals=[dict(term_id=p['term_id'], **p['totals']) for p in previews])
        # Atomic no-clobber publication on the same filesystem.
        os.link(tmp, destination)
        return result
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('destination')
    args = parser.parse_args()
    print(json.dumps(migrate_copy(args.source,args.destination),ensure_ascii=False,indent=2))
