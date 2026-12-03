"""Round-trip export checks against an isolated saved timetable."""
import unittest
from openpyxl import load_workbook
import main
import test_alpha5_final as base
from export80 import build, workbook
from export81 import generate


class ExportRoundTripTests(unittest.TestCase):
    setUp = base.ComparisonIntegrationTests.setUp
    add = base.ComparisonIntegrationTests.add

    def test_preview_matches_download(self):
        with main.db() as c:
            for view in ('classes', 'teachers'):
                for layout in ('matrix', 'individual'):
                    data = build(c, self.pid, 'a', view=view, layout=layout)
                    book = load_workbook(workbook(data))
                    for sheet, table in zip(book.worksheets, data['tables']):
                        actual = list(sheet.values)[2:]
                        expected = [table['headers']] + table['rows']
                        self.assertEqual(actual, [tuple(None if v == '' else v for v in row) for row in expected])

    def test_bundle_and_vnedu_positions(self):
        with main.db() as c:
            c.execute("UPDATE subjects SET vnedu='Tin học'")
            book = load_workbook(generate(c, self.pid, 'a', {'lop_s', 'gv_s', 'vnedu'}))
            self.assertEqual(book['TKB_LOP_S']['C6'].value, 'TIN - GV')
            self.assertEqual(book['TKB_GV_S']['C6'].value, 'TIN - 10A1')
            self.assertEqual(tuple(book['TKB_vnedu'].values)[1][:4], ('10A1', 'S', 1, 'Tin học'))

    def test_vnedu_mapping(self):
        with main.db() as c:
            cl = c.execute('SELECT id FROM classes').fetchone()[0]
            book = load_workbook(generate(c, self.pid, 'a', {'vnedu'}, standalone=True, class_map={f'{cl}:Chính khóa': '10A1-Mapped'}))
            rows = list(book['Sheet1'].values)
            self.assertEqual([r[:4] for r in rows[1:] if r[3]], [('10A1-Mapped', 'S', 1, 'TIN')])

    def test_bundle_effective_date_with_pcgd(self):
        with main.db() as c:
            c.execute("UPDATE projects SET effective=? WHERE id=?", ('07/12/2026', self.pid))
            for override, expected in (('', '07/12/2026'), ('14/12/2026', '14/12/2026')):
                for include_pcgd in (False, True):
                    selected = {kind + '_' + suffix for kind in ('lop', 'gv', 'to') for suffix in ('s', 'c', 'sc')}
                    if include_pcgd:
                        selected.add('pcgd')
                    book = load_workbook(generate(c, self.pid, 'a', selected, effective=override))
                    for sheet in book.worksheets:
                        if sheet.title.startswith('TKB_') or sheet.title == 'PCGD':
                            self.assertIn('Thực hiện từ ngày ' + expected, [cell.value for cell in sheet[3]], sheet.title)
