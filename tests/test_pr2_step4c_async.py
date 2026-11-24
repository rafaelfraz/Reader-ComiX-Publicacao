"""Step 4C: fake-Qt PDF constructor and measured asynchronous cloud CBZ read.

No Google token, Qt installation, or network access needed. An actual Windows
PySide6 test is separately marked as skipped outside that environment.
"""
import importlib.util
import io
from pathlib import Path
import sys
import threading
import time
import types
import unittest
from unittest import mock
import zipfile

from reader_comix.cloud.ranges import RangeReader

ROOT = Path(__file__).resolve().parents[1]


class FakeDevice:
    class OpenModeFlag:
        ReadOnly = 1

    def __init__(self, parent=None):
        self._open = False
    def open(self, mode):
        self._open = True
        return True
    def seek(self, pos):
        return True
    def close(self):
        self._open = False


class FakePdf:
    class Status:
        Loading = 1
        Ready = 2
        Error = 4
    failed = False

    def __init__(self, parent=None):
        self._status = None
    def load(self, device):
        assert device.isSequential() is False
        self._status = self.Status.Error if self.failed else self.Status.Ready
        return None  # Real QIODevice overload returns None, not Error enum.
    def status(self):
        return self._status
    def error(self):
        return None  # Regression: no `.name` may be assumed.
    def pageCount(self):
        return 6
    def close(self):
        pass


class FakePixmap:
    def loadFromData(self, data):
        return bool(data)


def load_with_fake_qt():
    fake_pyside = types.ModuleType('PySide6')
    qtcore = types.ModuleType('PySide6.QtCore')
    qtcore.QIODevice = FakeDevice
    qtpdf = types.ModuleType('PySide6.QtPdf')
    qtpdf.QPdfDocument = FakePdf
    qtgui = types.ModuleType('PySide6.QtGui')
    qtgui.QPixmap = FakePixmap
    pdf = types.ModuleType('reader_comix.formats.pdf')
    pdf.PdfBook = type('PdfBook', (), {})
    module_name = 'reader_comix.cloud._stub_remote_books_4c'
    with mock.patch.dict(sys.modules, {'PySide6':fake_pyside,
                                       'PySide6.QtCore':qtcore,
                                       'PySide6.QtPdf':qtpdf,
                                       'PySide6.QtGui':qtgui,
                                       'reader_comix.formats.pdf':pdf}):
        spec = importlib.util.spec_from_file_location(
            module_name, ROOT/'reader_comix/cloud/remote_books.py')
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        try:
            spec.loader.exec_module(module)
        finally:
            sys.modules.pop(module_name, None)
    return module, qtgui


class Streaming4CTests(unittest.TestCase):
    def test_qt_qiodevice_load_none_is_not_treated_as_error(self):
        module, _ = load_with_fake_qt()
        FakePdf.failed = False
        stream = RangeReader(1200, lambda a,b: b'X'*(b-a+1),block_size=256)
        book = module.RemotePdfBook(stream)
        self.assertEqual(len(book.pages),6)
        book.close()

    def test_pdf_error_without_name_shows_useful_failure(self):
        module, _ = load_with_fake_qt()
        FakePdf.failed = True
        stream = RangeReader(1200, lambda a,b: b'X'*(b-a+1),block_size=256)
        with self.assertRaisesRegex(ValueError,'Baixar para leitura offline'):
            module.RemotePdfBook(stream)
        FakePdf.failed = False

    def test_cbz_page_returns_pending_immediately_and_finishes_in_worker(self):
        module, qtgui = load_with_fake_qt()
        # >256 KiB per page ensures that navigating requests missing blocks.
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_STORED) as z:
            for n in range(4):
                z.writestr(f'{n+1:03}.png', b'PAGE'+bytes([n])*380000)
        raw = buffer.getvalue()
        def slow_fetch(a,b):
            time.sleep(0.018)
            return raw[a:b+1]
        stream = RangeReader(len(raw),slow_fetch,block_size=65536,memory_limit=2*1024*1024)
        comic = module.RemoteComicArchive(stream)
        try:
            start = time.monotonic()
            with mock.patch.dict(sys.modules, {'PySide6': types.ModuleType('PySide6'), 'PySide6.QtGui': qtgui}):
                with self.assertRaises(module.RemotePagePending):
                    comic.pixmap(0)
            self.assertLess(time.monotonic()-start,0.08)
            # Requests and progress/status counters remain responsive while
            # another thread fetches a slow page.
            start = time.monotonic()
            _ = stream.stats
            self.assertLess(time.monotonic()-start,0.06)
            deadline = time.monotonic()+4
            while not comic.page_ready(0) and time.monotonic()<deadline:
                time.sleep(0.025)
            self.assertTrue(comic.page_ready(0),'download task did not finish')
            with mock.patch.dict(sys.modules, {'PySide6': types.ModuleType('PySide6'), 'PySide6.QtGui': qtgui}):
                self.assertIsInstance(comic.pixmap(0),FakePixmap)
            self.assertTrue(0 < stream.stats.transferred < len(raw))
            self.assertLessEqual(comic._ready_bytes,comic.PAGE_CACHE_LIMIT)
        finally:
            comic.close()

    def test_gui_wiring_includes_both_navigation_modes(self):
        app=(ROOT/'reader_comix/legacy_app.py').read_text('utf8')
        ui=(ROOT/'reader_comix/ui/widgets.py').read_text('utf8')
        self.assertIn('def _refresh_remote_pages(self)', app)
        self.assertIn('self._remote_page_timer.start()', app)
        self.assertIn('isinstance(error, remote_books.RemotePagePending)', app)
        self.assertIn('isinstance(error, RemotePagePending)', ui)
        self.assertIn('self.loader.start(150)', ui)

    def test_range_stats_do_not_wait_for_locked_http(self):
        started = threading.Event()
        release = threading.Event()
        def fetching(a,b):
            started.set()
            release.wait(timeout=2)
            return b'x'*(b-a+1)
        reader = RangeReader(2048,fetching,block_size=256)
        worker=threading.Thread(target=lambda:reader.read(2),daemon=True)
        worker.start()
        try:
            self.assertTrue(started.wait(timeout=1))
            t=time.monotonic();stats=reader.stats
            self.assertLess(time.monotonic()-t,.08)
            self.assertEqual(stats.transferred,0)
        finally:
            release.set();worker.join(timeout=1)
            reader.close()


if __name__=='__main__':
    unittest.main()
