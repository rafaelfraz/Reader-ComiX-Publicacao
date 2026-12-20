import random
import unittest
from PySide6.QtCore import QRectF
from reader_comix.formats.pdf import _glyph_rectangles, _overlap_score, PdfReflowBook
from unittest.mock import Mock


def reference(boxes, source):
    return sum(r.intersected(QRectF(*b)).width()*r.intersected(QRectF(*b)).height()
               for r in boxes for b in source if r.intersects(QRectF(*b)))


class SpatialTests(unittest.TestCase):
    def test_utf16_gaps_surrogates_and_duplicate_ocr_boxes(self):
        chars = [(0,1,(8,4,1,3)), (2,4,(2,3,4,5)), (4,5,(2,3,4,5))]
        for start in range(7):
            for end in range(start+1,8):
                expected = [QRectF(*b) for a,z,b in chars if a < end and z > start]
                self.assertEqual(_glyph_rectangles(chars,start,end), expected)
        self.assertEqual(_glyph_rectangles([],0,1), [])

    def test_overlaps_exact_across_threshold(self):
        rng = random.Random(606)
        for n in (0,1,15,16,17,65,130):
            source = [(rng.random()*100,rng.random()*200,rng.random()*40,rng.random()*60)
                      for _ in range(n)]
            boxes = [QRectF(20,rng.random()*250,25,rng.uniform(-50,50)) for _ in range(n)]
            self.assertEqual(_overlap_score(boxes,source), reference(boxes,source))

    def test_long_crossing_box_and_touch(self):
        source = [(0,0,10,500)] + [(0,i,10,1) for i in range(100)]
        boxes = [QRectF(0,499,10,5), QRectF(0,500,10,2), QRectF(0,0,10,1)]
        self.assertEqual(_overlap_score(boxes,source), 30)

    def test_repeated_quote_ambiguous_or_unique(self):
        book = Mock(source_count=1)
        book.matches.return_value = [(0,3,'abc'), (5,8,'abc')]
        book.range_anchor.side_effect = lambda p,a,b: a
        book.source_rectangles.side_effect = lambda a: [[0,a,10,5]]
        resolve = PdfReflowBook.old_range_anchor
        self.assertIsNone(resolve(book,0,'abc',[[0,0,10,10]]))
        self.assertEqual(resolve(book,0,'abc',[[0,5,10,5]]),5)
