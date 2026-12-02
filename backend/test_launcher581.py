import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'macos991'))
from launcher_config import database_path, matches

class LauncherConfigTests(unittest.TestCase):
    def test_missing_config(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError): database_path(d)
    def test_explicit_database(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); (root/'macos991').mkdir()
            db = root/'working data.sqlite3'; db.touch()
            (root/'macos991/database-path.local').write_text(str(db))
            self.assertEqual(database_path(root), db.resolve())
    def test_missing_database(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); (root/'macos991').mkdir()
            (root/'macos991/database-path.local').write_text(str(root/'missing.db'))
            with self.assertRaises(RuntimeError): database_path(root)
            self.assertFalse((root/'missing.db').exists())
    def test_identity(self):
        info = {'version':'v','db':str(Path('/db')),'service':'label'}
        self.assertTrue(matches(info,'v',Path('/db'),'label'))
        self.assertFalse(matches(info,'v',Path('/db'),'other'))
        self.assertFalse(matches(info,'old',Path('/db'),'label'))
        self.assertFalse(matches(info,'v',Path('/other'),'label'))
