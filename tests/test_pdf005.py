import tempfile
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QEventLoop, QTimer
from reader_comix.formats.pdf import PdfReflowBook

PDF = Path(__file__).resolve().parents[1]/'samples/PDF_misto_PR2_passo3B.pdf'


class ProgressiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def open(self, **kwargs):
        book = PdfReflowBook(PDF, progressive=True, cache_dir=self.folder, **kwargs)
        self.addCleanup(book.close)
        return book

    def test_prefix_and_cache(self):
        for _ in range(2):
            book = self.open()
            self.assertEqual(len(book.chapters), 1)
            self.assertTrue(book.matches(0, 'PAGINA 1'))
            self.assertEqual(book.offsets, [0])
            book.advance_loading()
            self.assertEqual(len(book.chapters), 2)
            book.finish_loading()
            self.assertFalse(book.loading)
            self.assertEqual(len(book.chapters), 7)
            self.assertEqual(len(list(self.folder.glob('*.zip'))), 1)
            book.close()

    def test_cancel(self):
        book = self.open()
        book.schedule_loading(lambda b: self.fail(), self.fail)
        book.close()
        book.close()
        self.app.processEvents()
        self.assertFalse(book.loading)
        self.assertFalse(list(self.folder.iterdir()))

    def test_timer(self):
        loop = QEventLoop()
        seen = []
        errors = []
        book = self.open()
        def update(b):
            seen.append(len(b.chapters))
            if not b.loading:
                loop.quit()
        book.schedule_loading(update, errors.append)
        QTimer.singleShot(5000, loop.quit)
        loop.exec()
        self.assertEqual(errors, [])
        self.assertEqual(seen, list(range(2, 8)))

    def test_error(self):
        def progress(i, n):
            if i:
                raise RuntimeError('cancel')
        book = self.open(progress=progress)
        with self.assertRaisesRegex(RuntimeError, 'cancel'):
            book.advance_loading()
        self.assertFalse(book.loading)
        self.assertFalse(list(self.folder.iterdir()))
