from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import BadZipFile, ZipFile

from reader_comix.formats.comic import ComicArchive


class ArchiveTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'a.cbz'
        with ZipFile(self.path, 'w') as book:
            for i in range(5):
                book.writestr(f'{i}.jpg', bytes([65+i]) * 10)
        self.book = ComicArchive(self.path)
        self.addCleanup(self.book.close)

    def test_lru_and_close(self):
        for i in (0, 1, 2, 0, 3):
            self.assertEqual(self.book.read_page_bytes(i), bytes([65+i])*10)
        self.assertEqual(list(self.book._recent), [2, 0, 3])
        self.book.close()
        self.assertFalse(self.book._recent)

    def test_budget(self):
        self.book.RECENT_BYTES = 15
        for i in range(3):
            self.book.read_page_bytes(i)
        self.assertEqual(list(self.book._recent), [2])
        self.book.RECENT_BYTES = 9
        self.book.read_page_bytes(3)
        self.assertNotIn(3, self.book._recent)

    def test_prefetch_reuses_bytes(self):
        original = self.book.read_page_bytes(1)
        self.book.prefetch(1)
        self.assertIs(self.book._pending[1].result(timeout=3)[0], original)
        self.assertIs(self.book.read_page_bytes(1), original)

    def test_size_limit(self):
        self.book.pages[0].file_size = self.book.MAX_PAGE_BYTES + 1
        with self.assertRaises(ValueError):
            self.book.read_page_bytes(0)
        self.assertFalse(self.book._recent)

    def test_crc(self):
        self.book.close()
        self.path.write_bytes(self.path.read_bytes().replace(b'A'*10, b'Z'*10, 1))
        book = ComicArchive(self.path)
        self.addCleanup(book.close)
        with self.assertRaises(BadZipFile):
            book.read_page_bytes(0)
        self.assertFalse(book._recent)
