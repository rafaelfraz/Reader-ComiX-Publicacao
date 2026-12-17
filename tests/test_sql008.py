"""PERF-008 storage and real Qt tests with an isolated database."""
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from reader_comix.storage.library import Library


class SqlTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.lib = Library(self.root/'library.db', runtime=None)
        self.addCleanup(self.lib.db.close)

    def test_cursor_and_search(self):
        lib = self.lib
        lib.add_many((self.root/str(i)/'HQ.cbz', 10) for i in range(307))
        with lib.db:
            lib.db.execute("UPDATE books SET updated='2026', collection='Straße %_'")
            lib.db.execute("UPDATE books SET updated='2025' WHERE rowid % 2 = 0")
        result, after = [], None
        while rows := lib.books_page(100, after, 'STRASSE %_'):
            result.extend(r['path'] for r in rows)
            after = rows[-1]
            self.assertLessEqual(len(result), 307)
        self.assertEqual(result, [r['path'] for r in lib.books()])
        self.assertEqual(lib.books_page(query='missing%'), [])
        with self.assertRaises(ValueError):
            lib.books_page(-1)

    def test_rollback_and_progress(self):
        lib = self.lib
        a, b = self.root/'a.cbz', self.root/'b.cbz'
        lib.add(a, 9)
        lib.save(a, 5, False, 1.5)
        original = lib.get(a)['book_id']
        with self.assertRaises(sqlite3.IntegrityError):
            lib.add_many([(a, 21), (b, None)])
        self.assertEqual(lib.get(a)['total'], 9)
        lib.add_many([(a, 15), (b, 5)])
        row = lib.get(a)
        self.assertEqual((row['page'], row['book_id'], row['total']), (5, original, 15))

    def test_folder_boundaries(self):
        lib = self.lib
        for folder in ('HQ', 'HQ/sub', 'HQ2'):
            path = self.root/folder/'a.cbz'
            lib.add(path, 12)
            lib.db.execute("INSERT INTO cover_cache VALUES(?,1,'a','')", (lib.key(path),))
        covers, books = lib.folder_metadata(self.root/'HQ')
        self.assertEqual(len(books), 2)
        self.assertEqual(set(books), set(covers))

    def test_legacy_backup(self):
        path = self.root/'legacy.db'
        old = sqlite3.connect(path)
        with old:
            old.execute("""CREATE TABLE books(path TEXT PRIMARY KEY, title TEXT,
                page INTEGER, total INTEGER, collection TEXT, fit INTEGER,
                scale REAL, updated TEXT)""")
            old.execute("INSERT INTO books VALUES('old','HQ',7,12,'Geral',1,1,'2025')")
        old.close()
        migrated = Library(path, runtime=None)
        self.addCleanup(migrated.db.close)
        self.assertEqual(migrated.books_page()[0]['page'], 7)
        self.assertTrue(migrated.books()[0]['book_id'])
        snapshot = self.root/'legacy_antes_etapa4.sqlite3'
        self.assertTrue(snapshot.exists())
        backup = sqlite3.connect(snapshot)
        self.addCleanup(backup.close)
        self.assertEqual(backup.execute('SELECT page FROM books').fetchone(), (7,))
        self.assertNotIn('book_id', [r[1] for r in backup.execute('PRAGMA table_info(books)')])

    def test_gui(self):
        subprocess.run([sys.executable, '-m', 'tests.test_sql008'], check=True,
                       env=dict(os.environ, QT_QPA_PLATFORM='offscreen'), timeout=30)


if __name__ == '__main__':
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
    from reader_comix.legacy_app import Reader
    app = QApplication([])
    with TemporaryDirectory() as td:
        root = Path(td).resolve()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, td)
        w = Reader(root/'test.db')
        w.library.add_many((root/f'Número {i:03}.cbz', 12) for i in range(235))
        w.show()
        w.dock.show()
        w.refresh_library()
        app.processEvents()
        assert w.titles.count() == 100
        for count in (200, 235):
            w.titles.scrollToBottom()
            app.processEvents()
            assert w.titles.count() == count, w.titles.count()
        w.titles.setCurrentRow(220)
        saved = w.selected_path()
        w.refresh_library()
        assert w.selected_path() == saved
        w.search.setText('NÚMERO 234')
        assert w.titles.count() == 1
        w.close()
