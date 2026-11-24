"""Passo 5: small-block I/O and additive SQLite index regression tests.

Neither Windows/Qt nor Google authentication is needed to run this module.
"""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from reader_comix.cloud.ranges import RangeReader
from reader_comix.storage.library import Library


class EfficientRangeReaderTests(unittest.TestCase):
    def setUp(self):
        self.data = bytes(range(251)) * 17
        self.calls = []
        def fetch(first, last):
            self.calls.append((first, last))
            return self.data[first:last+1]
        self.reader = RangeReader(len(self.data), fetch, block_size=256,
                                  memory_limit=1024)

    def tearDown(self):
        self.reader.close()

    def test_single_block_read_matches_source_and_reuses_cache(self):
        self.reader.seek(17)
        self.assertEqual(self.reader.read(90), self.data[17:107])
        self.reader.seek(19)
        self.assertEqual(self.reader.read(30), self.data[19:49])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.reader.tell(), 49)

    def test_cross_block_read_preserves_position_and_eof(self):
        self.reader.seek(250)
        self.assertEqual(self.reader.read(1300), self.data[250:1550])
        self.assertEqual(self.reader.tell(), 1550)
        self.reader.seek(-10, 2)
        self.assertEqual(self.reader.read(300), self.data[-10:])
        self.assertEqual(self.reader.read(2), b'')

    def test_readinto_mutates_only_written_region(self):
        self.reader.seek(250)
        dest = bytearray(b'?' * 19)
        self.assertEqual(self.reader.readinto(memoryview(dest)[3:16]), 13)
        self.assertEqual(dest[:3], b'???')
        self.assertEqual(dest[3:16], self.data[250:263])
        self.assertEqual(dest[16:], b'???')
        self.assertEqual(self.reader.tell(), 263)

    def test_readinto_handles_large_buffer_and_partial_eof(self):
        self.reader.seek(200)
        dest = bytearray(len(self.data))
        self.assertEqual(self.reader.readinto(dest), len(self.data)-200)
        self.assertEqual(dest[:len(self.data)-200], self.data[200:])
        self.assertEqual(self.reader.readinto(bytearray(7)), 0)
        self.assertLessEqual(self.reader.stats.resident_bytes, self.reader.memory_limit)

    def test_closed_reader_rejects_reads_and_non_writable_buffers(self):
        with self.assertRaises(TypeError):
            self.reader.readinto(b'read only')
        self.reader.close()
        with self.assertRaises(ValueError):
            self.reader.read(3)
        with self.assertRaises(ValueError):
            self.reader.readinto(bytearray(3))


class LibraryIndexesTests(unittest.TestCase):
    def test_indexes_support_navigation_and_preserve_existing_records(self):
        with tempfile.TemporaryDirectory() as folder:
            db_path = Path(folder) / 'reader.sqlite3'
            book_path = Path(folder) / 'livro.cbz'
            library = Library(db_path, runtime=object())
            try:
                library.add(book_path, 200)
                library.toggle_mark(book_path, 4)
                library.toggle_mark(book_path, 38)
                library.add_highlight(book_path, 38, 'trecho teste', [])
                plan = ' '.join(str(row[3]) for row in library.db.execute(
                    'EXPLAIN QUERY PLAN SELECT * FROM highlights WHERE path=? ORDER BY page,id',
                    (library.key(book_path),)))
                self.assertIn('idx_highlights_path_page_id', plan)
                plan = ' '.join(str(row[3]) for row in library.db.execute(
                    'EXPLAIN QUERY PLAN SELECT page FROM bookmarks WHERE path=? ORDER BY page',
                    (library.key(book_path),)))
                self.assertIn('idx_bookmarks_path_page', plan)
                self.assertEqual(library.marks(book_path), [4, 38])
                self.assertEqual(library.highlights(book_path)[0]['text'], 'trecho teste')
            finally:
                library.db.close()
            # Index creation is idempotent and must never clear old records.
            again = Library(db_path, runtime=object())
            try:
                self.assertEqual(again.marks(book_path), [4, 38])
                self.assertEqual(again.highlights(book_path)[0]['text'], 'trecho teste')
                self.assertIn('idx_books_recent', {row[1] for row in
                    again.db.execute("PRAGMA index_list('books')")})
            finally:
                again.db.close()


if __name__ == '__main__':
    unittest.main()
