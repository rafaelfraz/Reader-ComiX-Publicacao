"""Check optional imports and reuse in a fresh Qt process."""
import os
import subprocess
import sys
import unittest


class StartupTests(unittest.TestCase):
    def test_ollama_offline(self):
        from io import BytesIO
        from reader_comix.translation.engine import OllamaTranslator, TranslationError

        def fake(request, timeout):
            self.assertEqual(request.full_url, 'http://127.0.0.1:11434/api/tags')
            return BytesIO(b'{"models":[{"name":"local"}]}')

        def offline(request, timeout):
            raise ConnectionError()

        self.assertEqual(OllamaTranslator(opener=fake).installed_models(), ['local'])
        with self.assertRaises(TranslationError):
            OllamaTranslator(opener=offline).installed_models()

    def test_first_use(self):
        subprocess.run([sys.executable, '-m', 'tests.test_start010'], check=True,
                       env=dict(os.environ, QT_QPA_PLATFORM='offscreen'), timeout=35)


if __name__ == '__main__':
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    from PySide6.QtCore import QSettings
    from PySide6.QtGui import QPainter, QPdfWriter
    from PySide6.QtWidgets import QApplication, QMessageBox
    from reader_comix.legacy_app import Reader

    app = QApplication([])
    with TemporaryDirectory() as td:
        root = Path(td)
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, td)
        w = Reader(root/'test.db')
        w.show()
        app.processEvents()
        w.reset_pdf_state()
        with patch.object(QMessageBox, 'information'):
            w.show_translation_panel()
        for mod in ('PySide6.QtPdf', 'reader_comix.formats.ocr',
                    'reader_comix.reading.mixed_pdf', 'reader_comix.reading.ocr_reflow',
                    'reader_comix.ui.translation_panel', 'reader_comix.translation.engine'):
            assert mod not in sys.modules, mod
        for n in range(2):
            pdf = root/f'page{n}.pdf'
            writer = QPdfWriter(str(pdf))
            painter = QPainter(writer)
            painter.drawText(500, 500, 'Reader test')
            painter.end()
            del painter, writer
            w.open_book(str(pdf))
            assert w.book is not None
            if not n:
                assert w.search_model is None
            w.find_field.setText('Reader')
            w.start_pdf_search()
            assert w.search_model.document() == w.book.document
            w.close_search()
            w.show_translation_panel()
            app.processEvents()
            assert w.translation_dock.book_id == w.library.get(pdf)['book_id']
            if n:
                assert w.translation_dock is dock and w.search_model is model
            dock, model = w.translation_dock, w.search_model
            dock.hide()
        assert 'reader_comix.formats.ocr' not in sys.modules
        from reader_comix.legacy_app import ocr_page_numbers
        assert ocr_page_numbers('1', 1) == [0]
        w.close()
        from PySide6.QtCore import QCoreApplication, QEvent
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        # Reopen after switching documents and verify both native and OCR cleanup.
        from reader_comix.formats.pdf import PdfBook
        first = root/'page0.pdf'
        first.rename(root/'closed.pdf')
        restored = PdfBook(root/'closed.pdf', {0: {'words': []}, 99: {'words': []}})
        assert set(restored.ocr_pages) == {0}
        assert restored.document.native is restored.native_document
        restored.close()
        restored.close()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        (root/'closed.pdf').unlink()
