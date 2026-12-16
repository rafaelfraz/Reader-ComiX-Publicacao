"""Pré-Release 2, passo 1: OCR scans must show dark paper without PDF writes."""

import hashlib
import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from reader_comix.reading.fixed_paper import (
    darken_pdf_image, darken_scanned_paper, is_full_page_raster,
    original_pdf_image_rectangles, scaled_ocr_word_rectangles,
)


class ScannedPdfAppearanceTests(unittest.TestCase):
    def image(self):
        image = Image.new('RGB', (200, 270), '#fafafa')
        ink = ImageDraw.Draw(image)
        # Text-like black bars plus a coloured illustration and gray photograph.
        ink.rectangle((22, 24, 93, 33), fill='black')
        ink.rectangle((22, 50, 80, 57), fill='#333333')
        ink.rectangle((138, 80, 186, 134), fill='#d32e32')
        ink.rectangle((151, 97, 161, 105), fill='white')  # title inside coloured art
        ink.rectangle((12, 157, 72, 164), fill='black')  # an OCR-missed title
        ink.rectangle((140, 180, 185, 235), fill='#777777')
        return image

    def ocr_record(self):
        return {'version': 1, 'words': [
            {'text': 'Exemplo', 'bbox': [21, 22, 74, 13], 'line': [1, 1, 1]},
            {'text': 'Leitura', 'bbox': [21, 48, 61, 11], 'line': [1, 1, 2]},
        ]}

    def pdf(self, folder, full_scan=True):
        import pymupdf
        image = self.image()
        data = io.BytesIO()
        image.save(data, format='PNG')
        pdf = pymupdf.open()
        page = pdf.new_page(width=200, height=270)
        bounds = page.rect if full_scan else pymupdf.Rect(130, 78, 185, 140)
        page.insert_image(bounds, stream=data.getvalue())
        pdf_path = folder / ('scan.pdf' if full_scan else 'mixed.pdf')
        pdf.save(str(pdf_path))
        pdf.close()
        return pdf_path

    def test_full_image_is_detected_as_scan_but_small_illustration_is_not(self):
        self.assertTrue(is_full_page_raster([(0, 0, 200, 270)], 200, 270))
        self.assertTrue(is_full_page_raster([(0, 0, 100, 270), (100, 0, 200, 270)], 200, 270))
        self.assertFalse(is_full_page_raster([(20, 20, 100, 100)], 200, 270))
        self.assertFalse(is_full_page_raster([], 200, 270))

    def test_ocr_scanned_page_has_black_paper_white_ink_and_preserved_color(self):
        image = self.image()
        words = [(21, 22, 95, 35), (21, 48, 82, 59)]
        result = darken_scanned_paper(image, words)
        self.assertEqual(result.getpixel((2, 2)), (5, 5, 5))
        self.assertEqual(result.getpixel((28, 28)), (255, 255, 255))
        self.assertEqual(result.getpixel((28, 53)), (204, 204, 204))
        self.assertEqual(result.getpixel((145, 92)), image.getpixel((145, 92)))
        self.assertEqual(result.getpixel((154, 101)), (255, 255, 255))
        self.assertEqual(result.getpixel((24, 160)), (255, 255, 255))
        self.assertEqual(result.getpixel((150, 200)), image.getpixel((150, 200)))
        self.assertEqual(image.getpixel((2, 2)), (250, 250, 250))

    def test_never_invert_full_scan_without_ocr_evidence(self):
        image = self.image()
        self.assertEqual(darken_scanned_paper(image, []).tobytes(), image.tobytes())
        with tempfile.TemporaryDirectory() as directory:
            path = self.pdf(Path(directory))
            output = darken_pdf_image(image, path, 0, None)
            self.assertEqual(output.getpixel((2, 2)), image.getpixel((2, 2)))

    def test_document_scan_is_recognised_and_read_only(self):
        image = self.image()
        with tempfile.TemporaryDirectory() as directory:
            path = self.pdf(Path(directory))
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertTrue(is_full_page_raster(original_pdf_image_rectangles(str(path), 0, 200, 270), 200, 270))
            result = darken_pdf_image(image, path, 0, self.ocr_record())
            self.assertEqual(result.getpixel((2, 2)), (5, 5, 5))
            self.assertEqual(result.getpixel((28, 28)), (255, 255, 255))
            self.assertEqual(result.getpixel((145, 92)), image.getpixel((145, 92)))
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_mixed_page_preserves_image_protection_even_with_ocr(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.pdf(Path(directory), full_scan=False)
            raster_rects = original_pdf_image_rectangles(str(path), 0, 200, 270)
            self.assertFalse(is_full_page_raster(raster_rects, 200, 270))
            # The embedded image area must remain unchanged.
            white = Image.new('RGB', (200, 270), 'white')
            ImageDraw.Draw(white).rectangle((135, 90, 165, 105), fill='black')
            result = darken_pdf_image(white, path, 0, self.ocr_record())
            self.assertEqual(result.getpixel((5, 5)), (0, 0, 0))
            self.assertEqual(result.getpixel((145, 97)), (0, 0, 0))

    def test_word_box_coordinates_are_scaled_and_malformed_boxes_ignored(self):
        record = {'words': [{'bbox': [5, 10, 15, 20]},
                            {'bbox': ['bad', 0, 4, 4]},
                            {'bbox': [0, 0, -5, 2]},
                            {'bbox': [1e100, 1e100, 1, 1]}]}
        self.assertEqual(scaled_ocr_word_rectangles(record, 200, 400, 100, 100),
                         ((10, 40, 40, 120),))

    def test_ui_uses_saved_page_ocr_in_dark_paper_transform(self):
        app = (Path(__file__).resolve().parents[1] / 'reader_comix/legacy_app.py').read_text('utf8')
        self.assertIn("ocr_record = getattr(self.book, 'ocr_records', {}).get(target)", app)
        self.assertIn('darken_pdf_pixmap(pixmap, self.current_path, target, ocr_record)', app)


if __name__ == '__main__':
    unittest.main()
