import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
from reader_comix.formats.comic import ComicArchive


class PrefetchTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'test.cbz'
        with ZipFile(self.path, 'w') as z:
            for i in range(4):
                z.writestr(f'{i}.jpg', bytes([i]))
        self.book = ComicArchive(self.path)
        self.addCleanup(self.book.close)

    def test_reuse_and_jump(self):
        b = self.book
        with patch.object(b, '_read_entry', wraps=b._read_entry) as read:
            b.prefetch(1)
            b._pending[1].result(timeout=3)
            b.prefetch(1)
            self.assertEqual(b.read_page_bytes(1), b'\x01')
            read.assert_called_once_with(1)
            b.prefetch(2)
            self.assertEqual(b.read_page_bytes(0), b'\x00')
            b.close()
            self.assertIsNone(b._pending)

    def test_skip(self):
        b = self.book
        b.pages[0].file_size = 9 * 1024**2
        b.pages[1].flag_bits |= 1
        for index in (-1, 0, 1, 4):
            b.prefetch(index)
        self.assertIsNone(b._pool)
        remote = ComicArchive(io.BytesIO(self.path.read_bytes()))
        self.addCleanup(remote.close)
        remote.prefetch(1)
        self.assertIsNone(remote._pool)

    def test_retry(self):
        b = self.book
        with patch.object(b, '_read_entry', side_effect=[OSError(), b'ok']):
            b.prefetch(1)
            self.assertIsInstance(b._pending[1].exception(timeout=3), OSError)
            self.assertEqual(b.read_page_bytes(1), b'ok')
