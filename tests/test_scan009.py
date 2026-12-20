"""Persistent scan index, isolated from user data."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from reader_comix.storage.library import Library
from reader_comix.ui.scan import ScanIndex, scan_library


class ScanIndexTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'HQ'
        self.root.mkdir()
        self.index = ScanIndex(self.root.parent / 'index.sqlite3')
        self.book = self.root / 'Edição 10.CBZ'
        self.book.write_bytes(b'a')
        self.cancel = Event()

    def scan(self, covers=None):
        return scan_library(self.root, {'.cbz'}, covers or {}, Library.key,
                            self.cancel, self.index)

    def rows(self):
        with closing(sqlite3.connect(self.index.path)) as db:
            return dict(db.execute('SELECT path,stamp FROM files'))

    def test_reopen_and_changes(self):
        self.scan()
        key = Library.key(self.book)
        self.assertIn(key, self.rows())
        covers = {key: dict(stamp=self.rows()[key], error='', cover=str(self.book))}
        with patch.object(self.index, 'update', side_effect=AssertionError):
            self.assertFalse(self.scan(covers)[3])
        self.index = ScanIndex(self.index.path)
        self.book.write_bytes(b'changed')
        self.assertIn(key, self.scan(covers)[3])
        self.assertTrue(self.rows()[key].endswith(':7'))
        moved = self.book.rename(self.root/'Edição 2.cbz')
        self.scan()
        self.assertEqual(list(self.rows()), [Library.key(moved)])
        moved.unlink()
        self.scan()
        self.assertEqual(self.rows(), {})

    def test_failed_or_offline_scan_keeps_index(self):
        self.scan()
        before = self.rows()
        with patch('os.scandir', side_effect=PermissionError):
            self.assertTrue(self.scan()[-1])
        self.assertEqual(before, self.rows())
        self.root.rename(self.root.parent/'offline')
        self.assertIsNone(self.scan())
        self.assertEqual(before, self.rows())

    def test_cancel_between_batches_rolls_back(self):
        self.scan()
        before = self.rows()
        with patch.object(self.cancel, 'is_set', side_effect=[False, True]):
            self.index.update(str(self.root), {str(n): '1:1' for n in range(300)}, self.cancel)
        self.assertEqual(before, self.rows())

    def test_bad_cache_does_not_block_books(self):
        self.index.path.write_bytes(b'not sqlite')
        self.assertEqual(self.scan()[1], [Library.key(self.book)])
