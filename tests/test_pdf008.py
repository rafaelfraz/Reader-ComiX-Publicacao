from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from reader_comix.formats.pdf import PdfReflowBook
from reader_comix.formats.epub import EpubBook, ReadingCancelled

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'samples/PDF_misto_PR2_passo3B.pdf'


class PaginationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def open(self, **kw):
        book = PdfReflowBook(PDF, cache_dir=False, **kw)
        self.addCleanup(book.close)
        return book

    def state(self, b):
        return (b.typography,b.margin,b.alignment,b.total,b.offsets[:],
                [c['count'] for c in b.chapters],list(b.pages))

    def test_reuse_and_lazy_selection(self):
        b = self.open()
        b.reflow(('Arial',18), margin='wide', alignment='left')
        old = self.state(b)
        b.reflow(('Times New Roman',28), margin='thin')
        with patch.object(b, '_layout_document', side_effect=AssertionError):
            b.reflow(['Arial',18], margin='wide', alignment='left')
        self.assertEqual(tuple(b.typography), old[0])
        self.assertEqual(self.state(b)[1:], old[1:])
        self.assertTrue(b.matches(0,'PAGINA 1'))
        self.assertTrue(b.source_rectangles(b.range_anchor(0,0,4)))

    def test_cancellation_hit_and_miss(self):
        b = self.open()
        b.reflow(('Arial',18))
        b.reflow(('Arial',22))
        old = self.state(b)
        layouts = b._layouts.copy()
        doc = b.chapter(0)
        def cancel(i,n):
            if i == 2:
                raise ReadingCancelled()
        for size in (18,28):
            with self.assertRaises(ReadingCancelled):
                b.reflow(('Arial',size), cancel)
            self.assertEqual(self.state(b), old)
            self.assertEqual(b._layouts, layouts)
            self.assertIs(b.chapter(0),doc)
            self.assertIsNone(b._reuse_counts)

    def test_lru_and_full_layout_equivalence(self):
        b = self.open()
        for size in (10,14,18,22,28,40):
            b.reflow(('Arial',size),margin='wide',alignment='left')
            for i,c in enumerate(b.chapters):
                self.assertEqual(c['count'],max(1,b.chapter(i).pageCount()))
        self.assertEqual(len(b._layouts),4)
        self.assertEqual(next(iter(b._layouts))[0],('Arial',18))

    def test_partial_not_cached(self):
        b = self.open(progressive=True)
        b.reflow(('Arial',18))
        self.assertFalse(b._layouts)
        b.finish_loading()
        expected = self.state(b)
        b.reflow(('Arial',18))
        self.assertEqual(self.state(b),expected)

    def test_epub_layout(self):
        b = EpubBook(ROOT/'samples/EPUB_multilingue_teste.epub')
        self.addCleanup(b.close)
        b.reflow(('Arial',18))
        self.assertEqual(sum(c['count'] for c in b.chapters),b.total)
        self.assertTrue(b.chapter(0).cmx_lines)
