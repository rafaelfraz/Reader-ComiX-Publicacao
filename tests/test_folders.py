"""Folder operations and history migration; no PySide6 necessary."""
import hashlib
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch

from reader_comix.storage.folders import FolderManager, FolderError, visible_entries
from reader_comix.storage.library import Library, StorageRuntime


def runtime():
    return StorageRuntime(
        document_fingerprint=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest(),
        validate_configuration=lambda p: p,
        pdf_reflow_type=object,
        reading_fonts=('Arial',), reading_sizes=(12,),
        reading_themes=('auto', 'black'), reading_margins=('medium',),
        reading_alignments=('original',), filters=('original', 'dark'))


class FolderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve() / 'Acervo'
        self.root.mkdir()
        self.library = Library(Path(self.tmp.name).resolve() / 'state.sqlite3', runtime=runtime())
        self.addCleanup(self.library.db.close)
        self.manager = FolderManager(self.library, self.root)

    def seed(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'document-content')
        self.library.add(path, 12)
        self.library.save(path, 5, False, 1.3, (True, False, True, True), (True, .47))
        self.library.toggle_mark(path, 4)
        self.library.add_highlight(path, 3, 'um trecho', [[1, 2, 3, 4]], comment='nota')
        self.library.save_visual(path, 'dark', 37)
        self.library.save_epub_location(path, {'index': 2})
        self.library.save_appearance(path, 'black', 'medium')
        self.library.save_pdf_mode(path, True, 3)
        self.library.save_ocr_page(path, 'demo', 1, {'version': 1, 'words': ['x']})
        with self.library.db:
            self.library.db.execute('INSERT INTO cover_cache VALUES (?,?,?,?)',
                                    (self.library.key(path), '1:2', 'old.png', ''))
        return self.library.get(path)['book_id']

    def assert_preserved(self, old, new, book_id):
        self.assertFalse(old.exists())
        self.assertTrue(new.is_file())
        self.assertIsNone(self.library.get(old))
        row = self.library.get(new)
        self.assertEqual(row['page'], 5)
        self.assertEqual(row['book_id'], book_id)
        self.assertEqual(self.library.marks(new), [4])
        self.assertEqual(self.library.highlights(new)[0]['comment'], 'nota')
        self.assertEqual(self.library.scroll_position(new), (True, .47))
        self.assertEqual(self.library.visual(new), ('dark', 37))
        self.assertEqual(self.library.epub_location(new), {'index': 2})
        self.assertEqual(self.library.pdf_mode(new), (True, 3))
        self.assertEqual(self.library.db.execute('SELECT count(*) FROM ocr_pages WHERE path=?',
                         (self.library.key(new),)).fetchone()[0], 1)
        self.assertEqual(self.library.db.execute('PRAGMA foreign_key_check').fetchall(), [])
        self.assertIsNone(self.library.db.execute('SELECT 1 FROM cover_cache WHERE path=?',
                            (self.library.key(old),)).fetchone())

    def test_home_shows_only_direct_children_and_global_search_finds_hidden_books(self):
        mangas = self.manager.create(self.root, 'Mangás')
        nested = self.manager.create(mangas, 'Série A')
        literature = self.manager.create(self.root, 'Livros')
        root_book = self.root / 'Avulso.pdf'
        manga = mangas / 'Capítulo 01.cbz'
        deep = nested / 'Capítulo 02.cbr'
        book = literature / 'Livro.epub'
        files = [str(root_book), str(manga), str(deep), str(book)]
        dirs = self.manager.folders()
        folders, visible = visible_entries(self.root, self.root, dirs, files)
        self.assertEqual(set(folders), {mangas, literature})
        self.assertEqual(visible, [str(root_book)])
        folders, visible = visible_entries(self.root, mangas, dirs, files)
        self.assertEqual(folders, [nested])
        self.assertEqual(visible, [str(manga)])
        folders, visible = visible_entries(self.root, self.root, dirs, files, 'capítulo')
        self.assertEqual(visible, [str(manga), str(deep)])
        self.assertEqual(folders, [])
        folders, visible = visible_entries(self.root, self.root, dirs, files, 'série a')
        self.assertEqual(folders, [nested])
        self.assertEqual(visible, [str(deep)])

    def test_create_move_and_keep_all_book_metadata(self):
        original = self.root / 'Livro.cbz'
        uid = self.seed(original)
        folder = self.manager.create(self.root, 'Mangás')
        new = self.manager.move_book(original, folder)
        self.assertEqual(new, folder / original.name)
        self.assert_preserved(original, new, uid)

    def test_rename_nested_folder_and_preserve_multiple_books(self):
        old_dir = self.manager.create(self.root, 'Ficção')
        nested = self.manager.create(old_dir, '2026')
        a = old_dir / 'A.pdf'
        b = nested / 'B.epub'
        uid_a = self.seed(a)
        uid_b = self.seed(b)
        renamed = self.manager.rename(old_dir, 'Literatura')
        self.assert_preserved(a, renamed / 'A.pdf', uid_a)
        self.assert_preserved(b, renamed / '2026' / 'B.epub', uid_b)
        self.assertFalse(old_dir.exists())
        self.assertEqual([p.relative_to(self.root).as_posix() for p in self.manager.folders()],
                         ['Literatura', 'Literatura/2026'])

    def test_empty_folders_are_visible_and_delete_is_restricted(self):
        folder = self.manager.create(self.root, 'Vazia')
        self.assertIn(folder, self.manager.folders())
        self.manager.delete_empty(folder)
        self.assertFalse(folder.exists())
        used = self.manager.create(self.root, 'Com arquivos')
        (used / 'file.txt').write_text('Do not delete')
        with self.assertRaises(FolderError):
            self.manager.delete_empty(used)
        self.assertTrue((used / 'file.txt').exists())

    def test_file_collision_rejects_without_overwrite(self):
        book = self.root / 'Duplicado.cbz'
        uid = self.seed(book)
        folder = self.manager.create(self.root, 'Coleção')
        collision = folder / book.name
        collision.write_bytes(b'keep')
        with self.assertRaises(FolderError):
            self.manager.move_book(book, folder)
        self.assertEqual(collision.read_bytes(), b'keep')
        self.assertEqual(self.library.get(book)['book_id'], uid)
        with self.assertRaises(FolderError):
            self.manager.create(self.root, 'Coleção')

    def test_invalid_names_and_directory_escape_are_rejected(self):
        for name in ('', '..', 'a/b', 'CON', 'AUX.txt', 'name:', 'bad\\path', 'trailing.', 'trailing '):
            with self.subTest(name=name), self.assertRaises(FolderError):
                self.manager.create(self.root, name)
        outside = Path(self.tmp.name).resolve() / 'outside.txt'
        outside.write_text('safe')
        with self.assertRaises(FolderError):
            self.manager.move_book(outside, self.root)
        self.assertTrue(outside.exists())
        with self.assertRaises(FolderError):
            self.manager.delete_empty(self.root)

    def test_db_failure_rolls_back_file_move(self):
        book = self.root / 'Livro.pdf'
        self.seed(book)
        folder = self.manager.create(self.root, 'Pasta')
        with patch.object(self.library, 'relocate_paths', side_effect=sqlite3.IntegrityError('simulated')):
            with self.assertRaises(sqlite3.IntegrityError):
                self.manager.move_book(book, folder)
        self.assertTrue(book.is_file())
        self.assertFalse((folder / book.name).exists())
        self.assertIsNotNone(self.library.get(book))

    def test_transaction_failure_rolls_back_disk_and_database(self):
        book = self.root / 'Livro.epub'
        uid = self.seed(book)
        folder = self.manager.create(self.root, 'Destino')
        with self.library.db:
            self.library.db.execute('''CREATE TRIGGER reject_rename BEFORE UPDATE OF path ON highlights
                BEGIN SELECT RAISE(ABORT, 'forced_failure'); END''')
        with self.assertRaises(sqlite3.IntegrityError):
            self.manager.move_book(book, folder)
        self.assertTrue(book.exists())
        self.assertFalse((folder / book.name).exists())
        self.assertEqual(self.library.get(book)['book_id'], uid)
        self.assertEqual(len(self.library.highlights(book)), 1)
        self.assertEqual(self.library.marks(book), [4])
        self.assertEqual(self.library.db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_existing_database_backup_created_once(self):
        existing_path = Path(self.tmp.name).resolve() / 'another.sqlite3'
        with closing(sqlite3.connect(existing_path)) as db:
            db.execute('CREATE TABLE old_state (value INTEGER)')
            db.execute('INSERT INTO old_state VALUES (7)')
            db.commit()
        first = Library(existing_path, runtime=runtime())
        snapshot = existing_path.with_name('another_antes_etapa4.sqlite3')
        self.assertTrue(snapshot.exists())
        with closing(sqlite3.connect(snapshot)) as backup:
            self.assertEqual(backup.execute('SELECT value FROM old_state').fetchone()[0], 7)
            self.assertNotIn('books', {r[0] for r in backup.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")})
        first.db.close()
        # Reopening never overwrites the original pre-upgrade snapshot.
        again = Library(existing_path, runtime=runtime())
        again.db.close()
        with closing(sqlite3.connect(snapshot)) as backup:
            self.assertNotIn('books', {r[0] for r in backup.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")})

    def test_external_symlinks_are_not_managed(self):
        outside = Path(self.tmp.name).resolve() / 'outside'
        outside.mkdir()
        link = self.root / 'link'
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest('Symbolic links unavailable without admin privileges')
        with self.assertRaises(FolderError):
            self.manager.create(link, 'unsafe')
        self.assertNotIn(link, self.manager.folders())

    def test_legacy_schema_gets_persistent_uid(self):
        book = self.root / 'Legacy.cbz'
        book.write_text('test')
        self.library.add(book, 2)
        uid = self.library.get(book)['book_id']
        self.library.db.close()
        reopened = Library(self.library.path, runtime=runtime())
        self.addCleanup(reopened.db.close)
        self.assertEqual(uid, reopened.get(book)['book_id'])


if __name__ == '__main__':
    unittest.main()
