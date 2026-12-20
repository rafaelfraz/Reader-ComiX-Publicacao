import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from reader_comix.legacy_app import Reader

PDF = str(Path(__file__).resolve().parents[1]/'samples/PDF_misto_PR2_passo3B.pdf')


class ReaderProgressiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, LOCALAPPDATA=temp.name)
        env.start()
        self.addCleanup(env.stop)
        self.r = Reader(Path(temp.name)/'test.db')
        self.addCleanup(self.r.close)

    def test_cancel_preserves_total_and_bookmark(self):
        r = self.r
        r.library.add(PDF, 42)
        self.assertTrue(r.open_book(PDF, True))
        book = r.book
        self.assertTrue(book.loading)
        self.assertEqual(r.library.get(PDF)['total'], 42)
        r.toggle_bookmark()
        r.show_home()
        QTest.qWait(30)
        self.assertFalse(book.loading)
        self.assertEqual(r.library.get(PDF)['total'], 42)
        self.assertTrue(r.open_book(PDF, True))
        self.assertFalse(r.book.loading)
        self.assertEqual(r.library.named_marks(PDF)[0]['page'], 0)

    def test_search_and_completion(self):
        r = self.r
        self.assertTrue(r.open_book(PDF, True))
        self.assertEqual(len(r.book.chapters), 1)
        r.find_field.setText('COLUNA ESQUERDA')
        r.start_pdf_search()
        for _ in range(250):
            QTest.qWait(20)
            if not r.book.loading and not r.search_timer.isActive():
                break
        self.assertFalse(r.book.loading)
        self.assertTrue(r.search_hits)
        self.assertEqual(r.library.get(PDF)['total'], len(r.book.pages))

    def test_advance_and_restore(self):
        r = self.r
        self.assertTrue(r.open_book(PDF, True))
        r.move(1)
        QTest.qWait(250)
        self.assertEqual(r.index, 1)
        r.show_home()
        self.assertTrue(r.open_book(PDF, True))
        self.assertEqual(r.index, 1)
