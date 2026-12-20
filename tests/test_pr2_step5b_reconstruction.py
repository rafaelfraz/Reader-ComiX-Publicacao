"""Regression guards for the safe rebuild from the Windows-approved 4C."""
from __future__ import annotations
import io
import random
import sqlite3
import tempfile
import unittest
from pathlib import Path
from reader_comix.cloud.ranges import RangeReader
from reader_comix.storage.library import Library

class RebuiltReaderTests(unittest.TestCase):
    def test_cloud_ranges_read_and_readinto_consistency(self):
        source=bytes(range(251))*79
        calls=[]
        def fetch(start,end):
            calls.append((start,end))
            return source[start:end+1]
        stream=RangeReader(len(source),fetch,block_size=257,memory_limit=1028)
        try:
            randomizer=random.Random(1122026)
            for _ in range(600):
                start=randomizer.randrange(len(source)+1)
                size=randomizer.randrange(0,800)
                stream.seek(start)
                if randomizer.choice((True,False)):
                    result=stream.read(size)
                else:
                    buff=bytearray(size)
                    count=stream.readinto(buff)
                    result=bytes(buff[:count])
                self.assertEqual(result,source[start:start+size])
                self.assertEqual(stream.tell(),start+len(result))
            self.assertLessEqual(stream.stats.resident_bytes,stream.memory_limit)
            self.assertTrue(calls)
        finally:
            stream.close()

    def test_old_library_bookmark_schema_migrates_without_data_loss(self):
        with tempfile.TemporaryDirectory() as td:
            db=Path(td)/'antiga.sqlite3'
            path=Library.key(Path(td)/'livro.cbz')
            conn=sqlite3.connect(db)
            conn.executescript("""
                CREATE TABLE books (
                    path TEXT PRIMARY KEY, title TEXT NOT NULL,
                    page INTEGER NOT NULL DEFAULT 0, total INTEGER NOT NULL,
                    collection TEXT NOT NULL DEFAULT 'Geral',
                    fit INTEGER NOT NULL DEFAULT 1,
                    scale REAL NOT NULL DEFAULT 1,
                    updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE bookmarks (
                    path TEXT NOT NULL REFERENCES books(path) ON DELETE CASCADE,
                    page INTEGER NOT NULL, PRIMARY KEY(path, page)
                );
            """)
            conn.execute('INSERT INTO books(path,title,total) VALUES(?,?,?)',(path,'Livro antigo',6))
            conn.execute('INSERT INTO bookmarks(path,page) VALUES(?,?)',(path,3))
            conn.commit();conn.close()
            for _ in range(2):
                library=Library(db,runtime=object())
                try:
                    self.assertEqual(library.marks(path),[3])
                    self.assertEqual(library.db.execute('SELECT title FROM books WHERE path=?',(path,)).fetchone()[0],'Livro antigo')
                    for table,index in [('books','idx_books_recent'),('bookmarks','idx_bookmarks_path_page'),('highlights','idx_highlights_path_page_id')]:
                        self.assertIn(index,{row[1] for row in library.db.execute(f'PRAGMA index_list({table})')})
                finally:
                    library.db.close()

    def test_trusted_cloud_reader_still_has_original_readinto(self):
        import inspect
        original=inspect.getsource(RangeReader.readinto)
        self.assertIn('self.read(len(buffer))',original)

if __name__=='__main__':unittest.main()
