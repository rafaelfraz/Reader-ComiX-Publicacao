import random
import os
from unittest import TestCase, skipUnless
from unittest.mock import patch
import pymupdf
from reader_comix.reading.pdf_native import load_transform, span_boxes


class GeometryTests(TestCase):
    def test_disabled(self):
        with patch.dict(os.environ, CMX_PDF_NATIVE='0'):
            self.assertIsNone(load_transform())

    def test_unavailable(self):
        with patch.dict(os.environ, CMX_PDF_NATIVE='1'), patch.dict('sys.modules', _pdf_geometry=None):
            self.assertIsNone(load_transform())

    def test_bad_batch(self):
        def bad(*args):
            raise ValueError
        self.assertIsNone(span_boxes([{'bbox': ()}], (), bad))
        self.assertIsNone(span_boxes([{}]*65537, (), bad))

    @skipUnless(os.getenv('CMX_PDF_NATIVE') == '1', 'optional Rust module disabled')
    def test_native_rotations(self):
        transform = load_transform()
        self.assertIsNotNone(transform)
        rng = random.Random(707)
        boxes = [(rng.uniform(-10,100),rng.uniform(-10,100),
                  rng.uniform(101,500),rng.uniform(101,600)) for _ in range(1024)]
        with pymupdf.open() as doc:
            page = doc.new_page(width=601.5,height=843.75)
            for angle in (0,90,180,270):
                page.set_rotation(angle)
                matrix = page.rotation_matrix
                expected = []
                for raw in boxes:
                    rect = pymupdf.Rect(raw).transform(matrix)
                    expected.append((rect.x0,rect.y0,rect.width,rect.height))
                self.assertEqual(transform(boxes,tuple(matrix)), expected)
        for raw in [(0,0,float('nan'),1),(1,0,0,1)]:
            with self.assertRaises(ValueError):
                transform([raw], (1,0,0,1,0,0))
