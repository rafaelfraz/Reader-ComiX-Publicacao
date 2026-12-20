from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from reader_comix.formats.pdf import PdfReflowBook


class CountOnlyLayoutTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        path = Path(__file__).resolve().parents[1] / 'samples/PDF_misto_PR2_passo3B.pdf'
        self.book = PdfReflowBook(path, cache_dir=False)
        self.addCleanup(self.book.close)

    def test_count_skips_paint_but_visible_chapter_keeps_theme_and_selection(self):
        b = self.book
        b.set_theme('black')
        with patch.object(b, 'capture_source_ink', side_effect=AssertionError), \
             patch.object(b, 'color_document', side_effect=AssertionError), \
             patch('reader_comix.formats.epub.capture_backgrounds', side_effect=AssertionError), \
             patch('reader_comix.formats.epub.recolor_paper', side_effect=AssertionError):
            b.reflow(('Arial', 22), margin='thin')
        doc = b.chapter(0)
        self.assertTrue(doc.cmx_source_ink)
        self.assertTrue(b.source_rectangles(b.range_anchor(0, 0, 4)))
        self.assertTrue(b.matches(0, 'PAGINA 1'))

    def test_table_rtl_and_styled_paragraph_geometry(self):
        b = self.book
        b.chapters[0]['html'] = (
            '<table bgcolor="#ffffcc"><tr><td>Texto</td><td>123</td></tr></table>'
            + '<p dir="rtl">مرحبا بالعالم</p>'
            + '<p><b>Teste</b> <span style="color:red">ação</span> 123</p>' * 75
        )
        for theme, size, margin, align in [('black', 18, 'wide', 'left'),
                                           ('sepia', 28, 'thin', 'justify')]:
            b.set_theme(theme)
            b.reflow(('Arial', size), margin=margin, alignment=align)
            count = b._layout_document(0, count_only=True)
            full = b._layout_document(0)
            self.assertGreater(full.pageCount(), 1)
            self.assertEqual(count.pageCount(), full.pageCount())
            self.assertEqual(count.toPlainText(), full.toPlainText())
            left, right = count.begin(), full.begin()
            while left.isValid():
                self.assertEqual(count.documentLayout().blockBoundingRect(left),
                                 full.documentLayout().blockBoundingRect(right))
                left, right = left.next(), right.next()
            self.assertFalse(right.isValid())
