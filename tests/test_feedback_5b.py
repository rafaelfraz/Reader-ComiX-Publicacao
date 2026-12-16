"""Regression tests for the user's Stage 5 Windows observations."""
import ast
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from reader_comix.storage.folders import FolderManager, FolderError
from reader_comix.storage.library import Library, StorageRuntime

ROOT = Path(__file__).resolve().parents[1]


def runtime():
    return StorageRuntime(
        document_fingerprint=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest(),
        validate_configuration=lambda p: p,
        pdf_reflow_type=object,
        reading_fonts=('Arial',), reading_sizes=(12,),
        reading_themes=('auto', 'black'), reading_margins=('medium',),
        reading_alignments=('original',), filters=('original', 'dark'))


class StageFiveBStorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve() / 'Library'
        self.root.mkdir()
        self.store = Library(Path(self.tmp.name).resolve() / 'bookstore.sqlite', runtime=runtime())
        self.addCleanup(self.store.db.close)
        self.manager = FolderManager(self.store, self.root)

    def seed(self, path, content=b'book', note='note', page=5):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        self.store.add(path, 16)
        self.store.save(path, page, False, 1., (False,False,True,False), (False,0.))
        self.store.add_highlight(path, page, note, [[10,10,40,12]], comment='preserve me')
        self.store.set_text_mark(path, page, note, note, [[10,10,40,12]])
        return self.store.get(path)['book_id']

    def test_moving_to_root_with_stale_db_path_retains_active_metadata_and_archives_old(self):
        """Screenshot case: the file is missing at the root, but its record remains."""
        old_root = self.root / 'Batman.cbz'
        orphan_id = self.seed(old_root, b'old book', note='old highlight', page=2)
        old_root.unlink()  # moved manually outside Reader; SQLite still registered
        source = self.root / 'HQs' / 'Batman.cbz'
        current_id = self.seed(source, b'new comic', note='new highlight', page=7)
        new = self.manager.move_book(source, self.root)
        self.assertEqual(new, old_root)
        self.assertEqual(self.store.get(new)['book_id'], current_id)
        self.assertNotEqual(orphan_id, current_id)
        self.assertEqual(self.store.get(new)['page'], 7)
        self.assertEqual(self.store.highlights(new)[0]['text'], 'new highlight')
        self.assertEqual(self.store.named_marks(new)[0]['name'], 'new highlight')
        archive = self.store.db.execute(
            'SELECT original_path,snapshot FROM orphaned_book_records').fetchall()
        self.assertEqual(len(archive), 1)
        self.assertEqual(archive[0]['original_path'], self.store.key(old_root))
        saved=json.loads(archive[0]['snapshot'])
        self.assertEqual(saved['books'][0]['book_id'], orphan_id)
        self.assertEqual(saved['highlights'][0]['text'], 'old highlight')
        self.assertEqual(saved['bookmarks'][0]['name'], 'old highlight')
        self.assertEqual(self.store.db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_stale_destination_if_source_never_registered(self):
        root_book = self.root / 'Book.pdf'
        self.seed(root_book, b'old')
        root_book.unlink()
        source = self.root / 'Folder' / 'Book.pdf'
        source.parent.mkdir()
        source.write_bytes(b'new')
        moved = self.manager.move_book(source, self.root)
        self.assertEqual(moved,root_book)
        self.assertIsNone(self.store.get(moved))  # registered when opened
        self.assertEqual(self.store.db.execute(
            'SELECT COUNT(*) FROM orphaned_book_records').fetchone()[0],1)

    def test_real_file_collision_still_forbidden(self):
        root_book = self.root / 'Book.pdf'
        root_book.write_bytes(b'present')
        source = self.root / 'Folder' / 'Book.pdf'
        source.parent.mkdir()
        source.write_bytes(b'new')
        with self.assertRaises(FolderError):
            self.manager.move_book(source,self.root)
        self.assertEqual(root_book.read_bytes(),b'present')
        self.assertTrue(source.exists())

    def test_old_highlight_without_anchor_removes_by_id(self):
        path=self.root/'Letters.pdf'
        self.seed(path)
        rec=self.store.highlights(path)[0]
        self.assertIsNone(rec['anchor'])
        self.assertTrue(self.store.clear_highlight(path,rec['id']))
        after=self.store.highlights(path)[0]
        self.assertEqual(after['kind'],'comment')
        self.assertEqual(after['comment'],'preserve me')
        self.assertFalse(self.store.clear_highlight(path,rec['id']))

    def test_old_highlight_without_comment_deleted_by_id(self):
        path=self.root/'Letters.pdf'
        self.seed(path)
        self.store.add_highlight(path,3,'old plain', [[1,1,2,2]])
        other=self.root/'Other.pdf'
        self.seed(other)
        row=next(r for r in self.store.highlights(path) if r['text']=='old plain')
        self.assertTrue(self.store.clear_highlight(path,row['id']))
        self.assertNotIn(row['id'],[r['id'] for r in self.store.highlights(path)])
        # Never delete a highlight from a different book.
        self.assertFalse(self.store.clear_highlight(other,row['id']))


class StageFiveBUiContracts(unittest.TestCase):
    def test_shortcut_is_shift_wheel_and_plain_wheel_navigates(self):
        src=(ROOT/'reader_comix/legacy_app.py').read_text('utf8')
        method=src.split('    def handle_reader_wheel(self,event):',1)[1].split('    def eventFilter',1)[0]
        self.assertIn('modifiers == Qt.KeyboardModifier.ShiftModifier',method)
        self.assertIn('elif modifiers == Qt.KeyboardModifier.NoModifier',method)
        self.assertIn('self.navigate(-1 if steps>0 else 1)',method)
        self.assertIn('modifiers == Qt.KeyboardModifier.ControlModifier',method)

    def test_bookmarks_are_distinct_rows_with_both_actions(self):
        src=(ROOT/'reader_comix/legacy_app.py').read_text('utf8')
        self.assertIn("setObjectName('readerEntryRow')",src)
        self.assertIn('edit=lambda mid=mark_id: self.rename_bookmark_by_id(mid)',src)
        self.assertIn('remove=lambda mid=mark_id: self.delete_mark_by_id(mid)',src)
        self.assertIn("self.sidebar_marks.setSpacing(5)",src)

    def test_old_highlights_direct_removal_by_identity(self):
        src=(ROOT/'reader_comix/legacy_app.py').read_text('utf8')
        self.assertNotIn('self.sidebar_highlights',src)
        self.assertIn('self.library.clear_highlight(self.current_path,highlight_id)',src)
        self.assertIn('return self.remove_highlight_by_id(-mark_id)',src)

    def test_continuous_animation_has_no_per_event_cubic_stall(self):
        src=(ROOT/'reader_comix/ui/widgets.py').read_text('utf8')
        self.assertIn('QEasingCurve.Type.Linear',src)
        self.assertNotIn('QEasingCurve.Type.InOutCubic',src)
        self.assertIn('round(distance / 2.8)',src)

if __name__=='__main__':
    unittest.main()
