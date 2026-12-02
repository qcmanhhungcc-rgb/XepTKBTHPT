"""Integration checks using an isolated SQLite database and real HTTP routes."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import main


class ComparisonIntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db_patch = patch.object(main, 'DB', Path(tmp.name) / 'test.sqlite3')
        db_patch.start()
        self.addCleanup(db_patch.stop)
        main.init()
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)
        school = self.add('schools', 'S', level='THPT')
        year = self.add('years', 'Y', school_id=school)
        term = self.add('terms', 'T', year_id=year)
        self.pid = self.add('projects', 'P', term_id=term)
        other = self.add('projects', 'Q', term_id=term)
        cl = self.add('classes', '10A1', grade=10, size=40, session='Cả hai')
        sub = self.add('subjects', 'TIN')
        teacher = self.add('teachers', 'GV')
        plan = self.add('plans', 'KH', term_id=term, class_id=cl, subject_id=sub, activity='Chính khóa', session='Sáng', periods=1)
        aid = self.add('assignments', 'PC', plan_id=plan, teacher_id=teacher, periods=1)
        slot = self.add('slots', 'S1', term_id=term, day=2, session='Sáng', period=1)
        row = dict(assignment_id=aid, slot_id=slot, class_id=cl, subject_id=sub, teacher_id=teacher, room_id=None)
        result = dict(rows=[row], session_scope='both', afternoon_unit='block3')
        with main.db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS solver_runs (id TEXT PRIMARY KEY, project_id INTEGER, created TEXT, result TEXT)')
            for rid, pid, data in [('a', self.pid, result), ('b', self.pid, result), ('missing', self.pid, dict(result, rows=[])), ('foreign', other, result), ('partial', self.pid, dict(result, class_ids=[cl]))]:
                c.execute('INSERT INTO solver_runs VALUES (?,?,?,?)', (rid, pid, '2026-01-01', json.dumps(data)))
        self.url = f'/api/solver/compare/{self.pid}'

    def add(self, table, code, **fields):
        response = self.client.post('/api/' + table, json=dict(code=code, name=code, **fields))
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()['id']

    def history(self):
        with main.db() as c:
            return [tuple(r) for r in c.execute('SELECT * FROM solver_runs ORDER BY id')]

    def test_valid_and_missing(self):
        before = self.history()
        response = self.client.post(self.url, json=['a', 'missing'])
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['recommended_ids'], ['a'])
        self.assertEqual(self.history(), before)

    def test_tie(self):
        response = self.client.post(self.url, json=['a', 'b'])
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['recommended_ids'], ['a', 'b'])

    def test_scope(self):
        response = self.client.post(self.url, json=['a', 'partial'])
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(response.json()['comparable'])
        self.assertEqual(response.json()['recommended_ids'], [])

    def test_foreign_project(self):
        self.assertEqual(self.client.post(self.url, json=['a', 'foreign']).status_code, 404)

    def test_invalid_selection(self):
        for ids in ([], ['a'], ['a', 'a'], [str(i) for i in range(11)]):
            self.assertEqual(self.client.post(self.url, json=ids).status_code, 400)
