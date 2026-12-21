import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile
from tests.isolation import run_python

class RasterPreview(unittest.TestCase):
    def test_zoom_and_export(self):
        import sys
        if __name__ != '__main__':
            run_python([sys.executable, '-m', 'tests.test_raster003'], qt=True, check=True, timeout=45)
            return
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication
        from PySide6.QtGui import QImageReader
        from PIL import Image
        from reader_comix.formats.comic import ComicArchive
        from reader_comix.ui.widgets import ContinuousView
        from reader_comix.legacy_app import Reader
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            Image.new('RGB', (4000,6000), 'red').save(root/'page.jpg')
            with ZipFile(root/'test.cbz','w') as z:
                z.write(root/'page.jpg','page.jpg')
            book = ComicArchive(root/'test.cbz')
            v = ContinuousView()
            try:
                v.transform = lambda pix,i: pix
                v.resize(1280,800)
                v.show()
                v.attach(book,0,0,'page',1)
                v.load_nearby()
                self.assertEqual(v.cache[0].width(),2000)
                self.assertEqual(v.sizes[0],(4000,6000))
                v.set_mode('manual',2)
                v.load_nearby()
                self.assertGreater(v.cache[0].width(),2000)
                Reader.save_jpeg(SimpleNamespace(book=book),0,str(root/'export.jpg'))
                self.assertEqual(QImageReader(str(root/'export.jpg')).size().toTuple(),(4000,6000))
            finally:
                v.detach()
                v.close()
                book.close()

if __name__ == '__main__':
    unittest.main()
