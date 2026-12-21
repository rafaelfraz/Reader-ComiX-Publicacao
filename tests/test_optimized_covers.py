"""Background comic cover and archive byte access, without needing Qt installed."""
import base64
import ast
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from reader_comix.formats.comic import ComicArchive
from tests.isolation import run_python

ROOT = Path(__file__).resolve().parents[1]
# Minimal valid PNG image (white 1x1 pixel) for test fixture.
PNG_BYTES = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO/j'+
    '0n8AAAAASUVORK5CYII=')


class CoverOptimizationTests(unittest.TestCase):
    def test_raw_bytes_for_undecoded_comic_page(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'small.cbz'
            with ZipFile(path, 'w') as archive:
                archive.writestr('1.png', PNG_BYTES)
                archive.writestr('2.png', PNG_BYTES)
            book = ComicArchive(path)
            try:
                self.assertEqual(book.read_page_bytes(0), PNG_BYTES)
                self.assertEqual(len(book.pages), 2)
            finally:
                book.close()

    def test_worker_returns_thumbnail_and_failure_without_gui(self):
        script = r'''
import base64
import sys
import tempfile
import types
from pathlib import Path
from zipfile import ZipFile

class SignalValue:
    def __init__(self): self.results=[]
    def emit(self, *data): self.results.append(data)
class QObject:
    def __init__(self, *a, **kw): pass
class QRunnable:
    def __init__(self, *a, **kw): pass
class Nested:
    KeepAspectRatio=1
    SmoothTransformation=2
class Qt:
    AspectRatioMode=Nested
    TransformationMode=Nested
class QImage:
    def __init__(self, data): self.data=data
    @classmethod
    def fromData(cls, data): return cls(data)
    def isNull(self): return not self.data.startswith(b'\x89PNG')
    def scaled(self, *args): return self
    def save(self, path, fmt):
        Path(path).write_bytes(self.data)
        return True

qt=types.ModuleType('PySide6')
core=types.ModuleType('PySide6.QtCore')
core.QObject=QObject
core.QRunnable=QRunnable
core.Signal=lambda *a:SignalValue()
core.Qt=Qt
gui=types.ModuleType('PySide6.QtGui')
gui.QImage=QImage
sys.modules['PySide6']=qt
sys.modules['PySide6.QtCore']=core
sys.modules['PySide6.QtGui']=gui

from reader_comix.ui.cover_workers import ComicCoverTask
with tempfile.TemporaryDirectory() as td:
    d=Path(td)
    good=d/'example.cbz'
    with ZipFile(good,'w') as archive:
        archive.writestr('page.png', b'\x89PNG'+b'test')
    sink=types.SimpleNamespace(ready=SignalValue())
    ComicCoverTask(7, str(good), '1:11', d, sink).run()
    assert len(sink.ready.results)==1
    generation, path, stamp, tmp, error, pages=sink.ready.results[0]
    assert generation==7 and path==str(good) and stamp=='1:11'
    assert not error and pages==1
    assert Path(tmp).read_bytes()==b'\x89PNGtest'
    bad=d/'wrong.cbz'
    bad.write_bytes(b'invalid')
    failed=types.SimpleNamespace(ready=SignalValue())
    ComicCoverTask(8, str(bad), '2:7', d, failed).run()
    assert failed.ready.results[0][4] and failed.ready.results[0][3]==''
'''
        run = run_python([sys.executable, '-c', script], cwd=ROOT,
                             capture_output=True, text=True, timeout=20)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_worker_never_uses_qpixmap_or_sqlite(self):
        path = ROOT / 'reader_comix/ui/cover_workers.py'
        tree = ast.parse(path.read_text(encoding='utf-8'))
        imported_names = {alias.name for item in ast.walk(tree)
                          if isinstance(item, (ast.Import, ast.ImportFrom))
                          for alias in item.names}
        self.assertNotIn('QPixmap', imported_names)
        self.assertNotIn('sqlite3', imported_names)
        self.assertIn('QImage', imported_names)


if __name__ == '__main__':
    unittest.main()
