"""Regression tests for a previously multi-second scanned-PDF dark mode."""
import time
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from reader_comix.reading.fixed_paper import darken_scanned_paper


ROOT = Path(__file__).resolve().parents[1]


class ScannedPdfPerformanceTests(unittest.TestCase):
    def test_large_scanned_paper_finishes_without_large_morphology(self):
        # The old full-resolution 35px Max/Min filters took ~20 seconds on
        # this 1800x2400 fixture. The regression limit is deliberately generous
        # for slower Windows machines; all final pixels remain full resolution.
        source = Image.new('RGB', (1800, 2400), '#fafafa')
        pen = ImageDraw.Draw(source)
        pen.rectangle((130, 180, 900, 210), fill='#131313')
        pen.rectangle((130, 300, 850, 325), fill='#404040')
        pen.rectangle((130, 420, 850, 450), fill='#101010')
        pen.rectangle((1150, 650, 1670, 1120), fill='#d32e32')
        pen.rectangle((1260, 800, 1320, 840), fill='white')
        pen.rectangle((1100, 1550, 1660, 2100), fill='#777777')
        started = time.perf_counter()
        result = darken_scanned_paper(source, ((120, 160, 915, 225),))
        seconds = time.perf_counter() - started
        self.assertLess(seconds, 10.0, f'Filtro da página levou {seconds:.1f}s')
        self.assertEqual(result.size, source.size)
        self.assertEqual(result.getpixel((30, 30)), (5, 5, 5))
        self.assertEqual(result.getpixel((160, 190)), (236, 236, 236))
        self.assertEqual(result.getpixel((1180, 700)), (211, 46, 50))
        self.assertEqual(result.getpixel((1280, 820)), (255, 255, 255))
        self.assertEqual(result.getpixel((1300, 1800)), (119, 119, 119))
        self.assertEqual(source.getpixel((30, 30)), (250, 250, 250))

    def test_dark_filter_route_handles_pdf_without_blanket_inversion(self):
        source = (ROOT / 'reader_comix' / 'legacy_app.py').read_text(encoding='utf8')
        part = source.split('    def transform_page(', 1)[1].split('    def set_filter(', 1)[0]
        self.assertIn("self.filter_mode == 'dark'", part)
        self.assertIn('adjusted = darken_pdf_pixmap(', part)
        self.assertIn('return adjusted', part)
        self.assertLess(part.index("self.filter_mode == 'dark'"), part.index("theme = self.library.appearance("))
        self.assertIn('return filter_pixmap(pixmap, self.filter_mode, self.filter_strength)', part)


if __name__ == '__main__':
    unittest.main()
