"""Source extraction and no-circular-import checks.

Smoke test of the extracted GUI modules uses small Qt stubs ONLY to verify
import order / Python name resolution; it is NOT a visual or Qt runtime test.
"""
import ast
import hashlib
import sys
import unittest
from pathlib import Path
from tests.baseline_archive import baseline
from tests.isolation import run_python

ROOT = Path(__file__).resolve().parents[1]

EXTRACTED = {
    "reader_comix/formats/comic.py": {"ComicArchive"},
    "reader_comix/formats/epub.py": {"EpubPackage", "EpubBook", "EpubTextDocument"},
    "reader_comix/formats/pdf.py": {"PdfBook", "FixedEpubBook", "PdfReflowBook"},
    "reader_comix/formats/ocr.py": {"OcrPageText", "OcrPdfDocument"},
}


class ExtractionTests(unittest.TestCase):
    def test_all_python_files_parse(self):
        # Excludes immutable baselines, which are separately hash-checked.
        for file in (ROOT / "reader_comix").rglob("*.py"):
            with self.subTest(path=str(file)):
                ast.parse(file.read_text(encoding="utf-8"))

    def test_engine_classes_live_in_format_modules_only(self):
        remaining = ast.parse((ROOT / "reader_comix/legacy_app.py").read_text(encoding="utf-8"))
        remaining_names = {n.name for n in remaining.body if isinstance(n, ast.ClassDef)}
        for relpath, names in EXTRACTED.items():
            moved = ast.parse((ROOT / relpath).read_text(encoding="utf-8"))
            moved_names = {n.name for n in moved.body if isinstance(n, ast.ClassDef)}
            for name in names:
                self.assertIn(name, moved_names)
                self.assertNotIn(name, remaining_names)

    def test_rollback_copy_matches_previous_stage(self):
        expected = hashlib.sha256(baseline("baseline_etapa2/baseline_etapa1/reader_comix/legacy_app.py")).hexdigest()
        self.assertEqual(expected, "15d955dc564a7edeb1f23804648487f31c353f4db9ab755e2aaf3c47a3bf3543")
        # Release 1 original must also remain byte-identical.
        original = baseline("baseline_release1/main_v09.3.py")
        self.assertEqual(hashlib.sha256(original).hexdigest(),
                         "a50f0dc12196c56154351c584f6782749d35a2054ec7025b6ac74426c6a3f495")

    def test_import_graph_and_epub_parser_using_qt_stubs(self):
        # Uses a fresh process so Qt simulation cannot change the host test process.
        script = r"""
import sys
import types
import tempfile
from pathlib import Path
from tests.baseline_archive import baseline
from zipfile import ZipFile

class PlaceholderMeta(type):
    def __getattr__(cls, name):
        return Placeholder()
class Stub(metaclass=PlaceholderMeta):
    def __init__(self, *args, **kwargs): pass
class Placeholder:
    def __getattr__(self, name): return self
    def __call__(self, *args, **kwargs): return self
    def __or__(self, other): return self
    def __ror__(self, other): return self

qt = types.ModuleType("PySide6")
for name in ("QtCore", "QtGui", "QtWidgets"):
    module = types.ModuleType("PySide6." + name)
    def get(symbol):
        if symbol == "Qt": return Placeholder()
        if symbol == "Signal": return lambda *a, **kw: Placeholder()
        if symbol == "Slot": return lambda *a, **kw: lambda fn: fn
        return Stub
    module.__getattr__ = get
    sys.modules[module.__name__] = module
sys.modules["PySide6"] = qt

import reader_comix.formats.comic as comic
import reader_comix.formats.epub as epub
import reader_comix.formats.pdf as pdf
import reader_comix.formats.ocr as ocr
import reader_comix.formats.openers as openers
import reader_comix.legacy_app as legacy

assert legacy.ComicArchive is comic.ComicArchive
assert legacy.EpubBook is epub.EpubBook
assert legacy.PdfBook is pdf.PdfBook
assert legacy.PdfReflowBook is pdf.PdfReflowBook
assert legacy.OcrPageText is ocr.OcrPageText
assert legacy.open_document is openers.open_document
assert openers.TEXT_BOOKS == (pdf.PdfBook, epub.EpubBook)

assert epub.epub_local("EPUB/content.opf", "chapters/01.xhtml") == "EPUB/chapters/01.xhtml"
assert epub.epub_local("EPUB/content.opf", "../../escape.xhtml") is None
assert epub.epub_local("EPUB/content.opf", "https://example.org/x") is None
assert epub.epub_local("EPUB/content.opf", "C:\\Windows") is None
try:
    epub.epub_xml(b"<!DOCTYPE x [ <!ENTITY leak 'a'> ]><x>&leak;</x>")
except ValueError:
    pass
else:
    raise AssertionError("Unsafe XML entity was accepted")

with tempfile.TemporaryDirectory() as temp:
    f = Path(temp) / "fixture.epub"
    with ZipFile(f, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="EPUB/content.opf"/></rootfiles></container>')
        z.writestr("EPUB/content.opf", '<package><metadata><title>Teste</title></metadata><manifest><item id="c" href="chapter.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="c"/></spine></package>')
        z.writestr("EPUB/chapter.xhtml", "<html><body>Teste</body></html>")
    pkg = epub.EpubPackage(f)
    assert pkg.title == "Teste"
    assert pkg.spine == ["EPUB/chapter.xhtml"]
    pkg.close()
"""
        completed = run_python([sys.executable, "-c", script], cwd=ROOT,
                                   capture_output=True, text=True, timeout=30)
        self.assertEqual(completed.returncode, 0,
                         f"Import/EPUB test failed:\n{completed.stdout}\n{completed.stderr}")


if __name__ == "__main__":
    unittest.main()
