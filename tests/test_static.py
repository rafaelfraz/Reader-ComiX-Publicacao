"""Static checks for the modularized project, no GUI dependencies."""
import ast
import hashlib
import unittest
from pathlib import Path
from tests.baseline_archive import baseline

ROOT = Path(__file__).resolve().parents[1]

class StaticTests(unittest.TestCase):
    def test_python_sources_parse(self):
        for name in ("main.py", "reader_comix/legacy_app.py",
                     "reader_comix/storage/library.py"):
            ast.parse((ROOT / name).read_text(encoding="utf-8"))

    def test_baseline_unchanged(self):
        expected = "a50f0dc12196c56154351c584f6782749d35a2054ec7025b6ac74426c6a3f495"
        actual = hashlib.sha256(baseline("baseline_release1/main_v09.3.py")).hexdigest()
        self.assertEqual(actual, expected)

    def test_library_extracted(self):
        app_ast = ast.parse((ROOT / "reader_comix/legacy_app.py").read_text(encoding="utf-8"))
        storage_ast = ast.parse((ROOT / "reader_comix/storage/library.py").read_text(encoding="utf-8"))
        self.assertNotIn("Library", [n.name for n in app_ast.body if isinstance(n, ast.ClassDef)])
        self.assertIn("Library", [n.name for n in storage_ast.body if isinstance(n, ast.ClassDef)])

if __name__ == "__main__":
    unittest.main()
