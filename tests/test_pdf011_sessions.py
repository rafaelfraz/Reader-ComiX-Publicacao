import logging
from contextlib import contextmanager
import os
import sys
import unittest
import weakref
import tempfile
from unittest.mock import patch
from pathlib import Path
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtTest import QTest
from reader_comix.reading.document_session import create, Sessions
from reader_comix.legacy_app import Reader

PDF = str(Path(__file__).resolve().parents[1]/'samples/PDF_misto_PR2_passo3B.pdf')


@contextmanager
def isolated_runtime_log():
    # A failed open creates a file handler which must not outlive this profile.
    with patch('reader_comix.runtime_log.LOGGER', logging.Logger('test-swap')) as logger:
        try:
            yield
        finally:
            for handler in logger.handlers[:]:
                logger.removeHandler(handler)
                handler.close()


class Lifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_state(self):
        for s in [Sessions(), create()[0]]:
            a = s.begin()
            self.assertTrue(s.commit(a))
            b = s.begin()
            self.assertFalse(s.runnable(a))
            with self.assertRaises(RuntimeError):
                s.begin()
            self.assertFalse(s.commit(a))
            self.assertTrue(s.abort(b))
            self.assertTrue(s.runnable(a))
            s.pause(True)
            self.assertFalse(s.runnable(a))
            s.pause(False)
            c = s.begin()
            self.assertTrue(s.commit(c))
            self.assertFalse(s.current(a))
            s.close()
            s.close()
            self.assertFalse(s.current(c))
            self.assertFalse(s.commit(c))

    def test_fallback(self):
        with patch.dict(os.environ, CMX_SESSION_BACKEND='rust'), patch.dict(sys.modules, _cmx_sessions=None):
            self.assertEqual(create()[1], 'python-fallback')

    def test_swap_abort_and_release(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, LOCALAPPDATA=tmp), isolated_runtime_log():
            r = Reader(Path(tmp)/'test.db')
            try:
                if os.getenv('CMX_SESSION_BACKEND') == 'rust':
                    self.assertEqual(r._backend, 'rust')
                self.assertTrue(r.open_book(PDF, True, source_page=0))
                ref = weakref.ref(r.book)
                token = r._active_token
                with patch.object(QMessageBox, 'warning'):
                    self.assertFalse(r.open_book(str(Path(tmp)/'missing.pdf')))
                self.assertIs(ref(), r.book)
                self.assertTrue(r._sessions.runnable(token))
                self.assertTrue(r.open_book(PDF, False))
                QTest.qWait(100)
                self.assertIsNone(ref())
                self.assertFalse(r._sessions.current(token))
                r.show_home()
                self.assertFalse(r._sessions.current(r._active_token))
            finally:
                r.close()
                QTest.qWait(30)

    def test_pause_close(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, LOCALAPPDATA=tmp):
            r = Reader(Path(tmp)/'test.db')
            try:
                self.assertTrue(r.open_book(PDF, True, source_page=0))
                r.book.pause_loading(True)
                QTest.qWait(80)
                self.assertEqual(len(r.book.chapters), 1)
                r.book.pause_loading(False)
                QTest.qWait(200)
                self.assertGreater(len(r.book.chapters), 1)
                r.show_home()
            finally:
                r.close()
                QTest.qWait(30)

    def test_modes(self):
        from reader_comix.formats.pdf import PdfBook, PdfReflowBook
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, LOCALAPPDATA=tmp):
            r = Reader(Path(tmp)/'test.db')
            try:
                r.show()
                self.assertTrue(r.open_book(PDF))
                self.assertIsInstance(r.book, PdfBook)
                self.assertTrue(r.open_book(PDF, True, source_page=0))
                self.assertIsInstance(r.book, PdfReflowBook)
                r.showMinimized()
                QTest.qWait(60)
                self.assertFalse(r.book._timer.isActive())
                self.assertTrue(r.book.loading)
                r.set_continuous(True)
                self.assertFalse(r.continuous)
                self.assertFalse(r.apply_appearance(('Arial',18),r.book.theme,r.book.margin))
                r.showNormal()
                for _ in range(100):
                    QTest.qWait(20)
                    if not r.book.loading:
                        break
                self.assertFalse(r.book.loading)
                with patch('reader_comix.reading.appearance.QFontDatabase.families', return_value=[]), \
                     patch.object(QMessageBox, 'warning', side_effect=AssertionError('unexpected modal warning')):
                    self.assertTrue(r.apply_appearance(('Arial',18),r.book.theme,r.book.margin))
                self.assertEqual(r.book.typography, ('Arial',18))
                r.move(1)
                self.assertEqual(r.index,1)
                r.set_continuous(True)
                self.assertTrue(r.continuous)
            finally:
                r.close()
                QTest.qWait(30)
