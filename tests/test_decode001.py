import io
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from reader_comix.formats.comic import ComicArchive


class DecodeTests(unittest.TestCase):
    def test_jpeg_budget_and_raw_access(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'pages.cbz'
            with ZipFile(path, 'w') as z:
                for i, size in enumerate([(50, 80), (2001, 3000)]):
                    buf = io.BytesIO()
                    Image.new('RGB', size, 'red').save(buf, 'JPEG')
                    z.writestr(f'{i}.jpg', buf.getvalue())
                z.writestr('2.jpg', b'broken')
            book = ComicArchive(path)
            try:
                for i in (1, 0, 2, 0):
                    book.prefetch_display(i)
                    data, image = book._pending[1].result(timeout=5)
                    self.assertEqual(image is not None, i == 0)
                    self.assertEqual(book.read_page_bytes(i), data)
            finally:
                book.close()
