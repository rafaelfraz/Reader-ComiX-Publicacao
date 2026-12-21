"""Etapa 6B: reversible dark paper and image-preserving PDF conversion."""
import io
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from reader_comix.reading.fixed_paper import darken_neutral_paper, original_pdf_image_rectangles
from tests.isolation import run_python

ROOT = Path(__file__).resolve().parents[1]


class DarkPaperPolicyTests(unittest.TestCase):
    def test_neutral_paper_changes_but_colored_illustrations_do_not(self):
        from PIL import Image, ImageDraw
        src = Image.new('RGB', (40, 40), 'white')
        draw = ImageDraw.Draw(src)
        draw.rectangle((1, 1, 5, 5), fill='black')
        draw.rectangle((7, 7, 9, 9), fill='#aaaaaa')
        draw.rectangle((12, 1, 15, 5), fill='#c41d27')  # vector colored ink
        draw.rectangle((20, 20, 32, 32), fill='white')  # embedded raster image
        draw.rectangle((23, 23, 27, 27), fill='black')
        draw.rectangle((28, 28, 31, 31), fill='#0000ff')
        out = darken_neutral_paper(src, [(20, 20, 33, 33)])
        self.assertEqual(out.getpixel((0, 0)), (0, 0, 0))
        self.assertEqual(out.getpixel((2, 2)), (255, 255, 255))
        self.assertEqual(out.getpixel((8, 8)), (85, 85, 85))
        self.assertEqual(out.getpixel((13, 3)), src.getpixel((13, 3)))
        for xy in ((21, 21), (24, 24), (29, 29)):
            self.assertEqual(out.getpixel(xy), src.getpixel(xy))
        self.assertEqual(src.getpixel((0, 0)), (255, 255, 255))

    def test_image_coordinates_are_recovered_from_real_pdf(self):
        try:
            import pymupdf
        except ImportError:
            self.skipTest('PyMuPDF not installed')
        from PIL import Image
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            img = Image.new('RGB', (60, 25), 'red')
            out = io.BytesIO()
            img.save(out, format='PNG')
            filename = folder / 'sample.pdf'
            doc = pymupdf.open()
            page = doc.new_page(width=200, height=300)
            page.insert_image(pymupdf.Rect(20, 80, 140, 130), stream=out.getvalue())
            page.insert_text((25, 30), 'Texto preto original')
            doc.save(str(filename))
            doc.close()
            rects = original_pdf_image_rectangles(str(filename), 0, 400, 600)
            self.assertIsNotNone(rects)
            self.assertEqual(len(rects), 1)
            self.assertEqual(tuple(round(n) for n in rects[0]), (40, 160, 280, 260))

    def test_default_original_pdf_not_reprocessed_and_continuous_passes_index(self):
        app = (ROOT / 'reader_comix/legacy_app.py').read_text('utf8')
        widgets = (ROOT / 'reader_comix/ui/widgets.py').read_text('utf8')
        self.assertIn("elif theme == 'black' and not isinstance(self.book, FixedEpubBook)", app)
        self.assertIn('self.transform_page(self.book.pixmap(index), index)', app)
        self.assertIn('self.transform(pixmap, index)', widgets)
        self.assertNotIn("elif effective == 'black'", app)

    def test_reflow_paper_is_recolored_at_creation_and_theme_toggle(self):
        source = (ROOT / 'reader_comix/formats/epub.py').read_text('utf8')
        self.assertIn('capture_backgrounds(doc)', source)
        self.assertGreaterEqual(source.count('recolor_paper(doc, self.colors[0])'), 2)
        self.assertIn('if part.isValid() and not part.charFormat().isImageFormat()',
                      (ROOT / 'reader_comix/reading/paper.py').read_text('utf8'))

    def test_qt_free_paper_brush_policy(self):
        script = r'''
import sys,types
class QColor:
    def __init__(self, color):
        if color=='white': color='#ffffff'
        self.r,self.g,self.b = tuple(int(color[i:i+2],16) for i in (1,3,5))
    def isValid(self): return True
    def alpha(self): return 255
    def red(self): return self.r
    def green(self): return self.g
    def blue(self): return self.b
    def name(self): return '#%02x%02x%02x' % (self.r,self.g,self.b)
class QBrush:
    def __init__(self, value):
        self.c=value.c if isinstance(value,QBrush) else value
    def style(self):return 'solid'
    def color(self):return self.c
class QTextFormat:
    class Property:
        BackgroundBrush=2
class QTextCursor:pass
module=types.ModuleType('PySide6.QtGui')
for k,v in locals().copy().items():
    if k in ('QColor','QBrush','QTextFormat','QTextCursor'):setattr(module,k,v)
sys.modules['PySide6']=types.ModuleType('PySide6')
sys.modules['PySide6.QtGui']=module
from reader_comix.reading.paper import is_light_paper,themed_background
assert is_light_paper(QColor('#ffffff'))
assert is_light_paper(QColor('#f9f9f9'))
assert not is_light_paper(QColor('#fbdeda'))
assert not is_light_paper(QColor('#bbbbbb'))
assert themed_background(QBrush(QColor('#ffffff')),True).color().name()=='#000000'
assert themed_background(QBrush(QColor('#fada00')),True).color().name()=='#fada00'
assert themed_background(QBrush(QColor('#ffffff')),False).color().name()=='#ffffff'
'''
        result = run_python([sys.executable, '-c', script], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_pdf_fixture_has_embedded_image(self):
        pdf = ROOT / 'samples/PDF_tema_papel_e_imagem_teste.pdf'
        self.assertTrue(pdf.is_file())
        try:
            import pymupdf
        except ImportError:
            self.skipTest('PyMuPDF not installed')
        with pymupdf.open(str(pdf)) as document:
            self.assertEqual(len(document), 1)
            self.assertGreater(len(document[0].get_image_info(xrefs=False)), 0)

    def test_synthetic_book_has_authored_white_paper_and_image(self):
        p=ROOT / 'samples' / 'EPUB_tema_papel_teste.epub'
        with ZipFile(p) as book:
            chapter=book.read('EPUB/chapter.xhtml').decode('utf8')
            self.assertIn('background-color:#ffffff',chapter)
            self.assertIn('<img',chapter)
            self.assertIn('color:#cc0000',chapter)
            self.assertIn('color:#ffffff',chapter)


if __name__ == '__main__':
    unittest.main()
