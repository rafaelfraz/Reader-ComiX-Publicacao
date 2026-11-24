"""Storage smoke tests require only the Python standard library."""
import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing

from reader_comix.storage.library import Library, StorageRuntime


class FakeReflow:
    def __init__(self, pages):
        self.pages = pages


def fake_validate(data):
    if data.get("version") != 1:
        raise ValueError("Invalid version")
    return data


def runtime():
    return StorageRuntime(
        document_fingerprint=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest(),
        validate_configuration=fake_validate,
        pdf_reflow_type=FakeReflow,
        reading_fonts=("Arial", "Times New Roman", "OpenDyslexic"),
        reading_sizes=(10, 12, 14),
        reading_themes={"auto": None, "white": None, "black": None, "sepia": None},
        reading_margins={"medium": None, "thin": None, "wide": None},
        reading_alignments={"original": None, "left": None},
        filters={"original": None, "dark": None, "bw": None},
    )


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db_path = self.root / "test.sqlite3"
        self.book = self.root / "book.cbz"
        self.book.write_bytes(b"test-content")
        self.library = Library(self.db_path, runtime=runtime())
        self.addCleanup(self.library.db.close)

    def test_schema_and_progress_persist_after_reopening(self):
        self.library.add(self.book, 12)
        self.library.save(self.book, 4, True, 1.25,
                          options=(False, False, True, True),
                          continuous=(True, 0.4))
        self.library.db.close()
        replacement = Library(self.db_path, runtime=runtime())
        self.addCleanup(replacement.db.close)
        row = replacement.get(self.book)
        self.assertEqual(row["page"], 4)
        self.assertEqual(row["total"], 12)
        self.assertAlmostEqual(row["scale"], 1.25)
        self.assertEqual(replacement.options(self.book), (False, False, True, True))
        self.assertEqual(replacement.scroll_position(self.book), (True, 0.4))

    def test_bookmarks_and_highlights(self):
        self.library.add(self.book, 8)
        self.library.toggle_mark(self.book, 2)
        self.assertEqual(self.library.marks(self.book), [2])
        self.library.toggle_mark(self.book, 2)
        self.assertEqual(self.library.marks(self.book), [])
        self.library.add_highlight(self.book, 1, "palavra", [[1, 2, 3, 4]])
        rows = self.library.highlights(self.book)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["text"], "palavra")
        self.library.remove_highlight(rows[0]["id"])
        self.assertFalse(self.library.highlights(self.book))

    def test_preset_validation_and_pdf_reflow(self):
        self.library.add(self.book, 8)
        self.library.save_preset("Demo", {"version": 1})
        self.assertEqual(self.library.preset("Demo"), {"version": 1})
        self.library.reflow_records(self.book, FakeReflow([1, 2, 3]))
        self.assertEqual(self.library.get(self.book)["total"], 3)

    def test_expected_schema_tables_exist(self):
        with closing(sqlite3.connect(self.db_path)) as conn:
            tables = {row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertTrue({"books", "bookmarks", "highlights", "appearance",
                         "reading_presets", "ocr_pages"}.issubset(tables))


    def test_bookmark_migration_from_old_schema(self):
        legacy_path = self.root / "older.sqlite3"
        with closing(sqlite3.connect(legacy_path)) as db:
            db.executescript("""
                PRAGMA foreign_keys=ON;
                CREATE TABLE books (
                    path TEXT PRIMARY KEY, title TEXT NOT NULL, page INTEGER NOT NULL DEFAULT 0,
                    total INTEGER NOT NULL, collection TEXT NOT NULL DEFAULT 'Geral',
                    fit INTEGER NOT NULL DEFAULT 1, scale REAL NOT NULL DEFAULT 1,
                    updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE bookmarks (
                    path TEXT NOT NULL REFERENCES books(path) ON DELETE CASCADE,
                    page INTEGER NOT NULL, PRIMARY KEY(path, page)
                );
            """)
            db.execute("INSERT INTO books(path,title,total) VALUES (?,?,?)",
                       (Library.key(self.book), "book", 5))
            db.execute("INSERT INTO bookmarks(path,page) VALUES (?,?)",
                       (Library.key(self.book), 3))
            db.commit()
        upgraded = Library(legacy_path, runtime=runtime())
        self.addCleanup(upgraded.db.close)
        self.assertEqual(upgraded.marks(self.book), [3])
        self.assertIn("anchor", {row[1] for row in upgraded.db.execute('PRAGMA table_info(bookmarks)')})


if __name__ == "__main__":
    unittest.main()
