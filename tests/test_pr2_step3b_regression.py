"""PR2 Passo 3B: prevent fixture image reuse and preserve visual columns."""
import json
import unittest
from io import BytesIO
from pathlib import Path

import pymupdf
from PIL import Image

from reader_comix.reading.mixed_pdf import (
    Segment, column_layout_stream, merge_segments, native_text_rectangles,
    unrepresented_ocr, text_only_raster,
)
from reader_comix.reading.ocr_reflow import ocr_paragraphs

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'samples' / 'PDF_misto_PR2_passo3B.pdf'
RECORDS = ROOT / 'samples' / 'OCR_misto_referencia_PR2_3B.json'


class MixedPdfCorrections3B(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = json.loads(RECORDS.read_text('utf8'))

    def test_page3_photograph_not_accidentally_reused_from_page2(self):
        with pymupdf.open(PDF) as pdf:
            scan_page2 = [b for b in pdf[1].get_text('rawdict')['blocks'] if b['type'] == 1]
            images_page3 = [b for b in pdf[2].get_text('rawdict')['blocks'] if b['type'] == 1]
            self.assertEqual(len(scan_page2), 1)
            self.assertEqual(len(images_page3), 2)
            self.assertNotEqual(scan_page2[0]['image'], images_page3[1]['image'],
                                'The figure on page 3 must not be the previous page scan')
            self.assertTrue(text_only_raster(images_page3[0]['image']))
            self.assertFalse(text_only_raster(images_page3[1]['image']))
            with Image.open(BytesIO(images_page3[1]['image'])) as photograph:
                r, g, b = photograph.convert('RGB').getpixel((100, 60))
                self.assertGreater(max(r, g, b) - min(r, g, b), 30,
                                   'Page 3 needs a real colour image, not a monochrome scan')

    def test_page3_retains_photo_and_single_ocr_text(self):
        with pymupdf.open(PDF) as pdf:
            page = pdf[2]
            raw = page.get_text('rawdict', sort=True)['blocks']
            remaining = unrepresented_ocr(self.records['2'],
                                          native_text_rectangles(raw, page.rotation_matrix))
            paragraphs = ocr_paragraphs(remaining, page.rect.width, page.rect.height)
            segments = merge_segments(raw, paragraphs, width=page.rect.width,
                                      height=page.rect.height)
            self.assertEqual(sum(s.kind == 'ocr' for s in segments), 1)
            self.assertEqual(sum(s.kind == 'image' for s in segments), 1)
            self.assertEqual(sum('Texto reconhecido' in s.value.text for s in segments
                                 if s.kind == 'ocr'), 1)
            self.assertFalse(any(isinstance(item, str)
                                 for item in column_layout_stream(segments, page.rect.width)))

    def test_columns_are_side_by_side_with_page_title_above(self):
        with pymupdf.open(PDF) as pdf:
            page = pdf[5]
            segments = merge_segments(page.get_text('rawdict', sort=True)['blocks'], [],
                                      width=page.rect.width, height=page.rect.height)
            items = list(column_layout_stream(segments, page.rect.width))
            self.assertEqual(len([item for item in items if isinstance(item, str)]), 3)
            self.assertEqual(items[0].kind, 'native', 'The page heading stays full-width')
            self.assertIn('width="50%"', items[1])
            middle = items.index('</td><td width="50%" valign="top">')
            left = [item for item in items[2:middle] if isinstance(item, Segment)]
            right = [item for item in items[middle + 1:-1] if isinstance(item, Segment)]
            self.assertEqual(len(left), 3)
            self.assertEqual(len(right), 3)
            self.assertTrue(all(item.bbox[0] < page.rect.width / 2 for item in left))
            self.assertTrue(all(item.bbox[0] > page.rect.width / 2 for item in right))
            self.assertEqual(items[-1], '</td></tr></table>')

    def test_columns_must_not_trigger_for_unrelated_sections(self):
        fake = [Segment('native', (10, 20, 100, 40), {}),
                Segment('native', (10, 45, 100, 65), {}),
                Segment('native', (400, 400, 490, 420), {}),
                Segment('native', (400, 425, 490, 445), {})]
        self.assertEqual(list(column_layout_stream(fake, 595)), fake)
        self.assertEqual(list(column_layout_stream(fake, 0)), fake)
        self.assertEqual(list(column_layout_stream(fake, float('nan'))), fake)

    def test_no_columns_when_images_or_tables_break_the_band(self):
        fake = [Segment('native', (10, 20, 100, 40), {}),
                Segment('native', (10, 45, 100, 65), {}),
                Segment('image', (150, 60, 290, 260), {}),
                Segment('native', (400, 20, 490, 40), {}),
                Segment('native', (400, 45, 490, 65), {})]
        self.assertEqual(list(column_layout_stream(fake, 595)), fake)

    def test_fixture_uses_distinct_filename_to_avoid_stale_ocr(self):
        self.assertIn('passo3B', PDF.name)
        self.assertFalse((ROOT/'samples/PDF_misto_PR2_passo3.pdf').exists())


if __name__ == '__main__':
    unittest.main()
