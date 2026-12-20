"""PDF-004: cache persistence is optional and never changes source data."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from zlib import error as CompressionError

import pymupdf
from PySide6.QtWidgets import QApplication
from reader_comix.formats.pdf import PdfReflowBook
from reader_comix.reading import pdf_structure_cache as cache

ROOT = Path(__file__).resolve().parents[1]


class PdfStructureCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cache = self.root / 'cache'
        self.pdf = self.root / 'book.pdf'
        with pymupdf.open() as doc:
            for i in range(3):
                page = doc.new_page()
                page.insert_text((60, 60), f'chapter {i} original')
                if i == 1:
                    page.set_rotation(90)
            doc.save(self.pdf)

    def load(self, **options):
        with_options = dict(cache_dir=self.cache, **options)
        book = PdfReflowBook(self.pdf, **with_options)
        self.addCleanup(book.close)
        return book

    def snapshot(self, book):
        return (book.chapters, book.offsets, book.total, book.package.images.copy(),
                book.package.warnings.copy(), book.scanned_pages, book.ocr_reflow_pages,
                book.mixed_pages, book.table_pages, book.visual_fallback_pages,
                book.vector_fallback_pages)

    def archives(self):
        return list(self.cache.glob('pdf-structure-*.zip'))

    def test_warm_skips_extraction_and_preserves_structure(self):
        source = hashlib.sha256(self.pdf.read_bytes()).hexdigest()
        cold = self.load()
        expected = self.snapshot(cold)
        before = self.archives()
        self.assertEqual(len(before), 1)
        progress = []
        with patch.object(pymupdf.Page, 'get_text', side_effect=AssertionError('cache miss')):
            warm = self.load(progress=lambda i, n: progress.append((i, n)))
        self.assertEqual(self.snapshot(warm), expected)
        self.assertEqual(progress, [(i, 3) for i in range(3)])
        self.assertEqual(self.archives(), before)
        self.assertEqual(hashlib.sha256(self.pdf.read_bytes()).hexdigest(), source)

    def test_ocr_changes_invalidate_and_mixed_book_stays_equivalent(self):
        self.load()
        before = self.archives()
        records = {0: {'version': 1, 'words': [
            {'text': 'OCR adicional', 'bbox': [65, 110, 90, 13], 'line': [1, 1, 1]}
        ]}}
        cold = self.load(ocr_records=records)
        self.assertEqual(cold.mixed_pages, [0])
        self.assertEqual(len(self.archives()), 2)
        self.assertNotEqual(self.archives(), before)
        with patch.object(pymupdf.Page, 'get_text', side_effect=AssertionError('cache miss')):
            warm = self.load(ocr_records=records)
        self.assertEqual(self.snapshot(cold), self.snapshot(warm))
        self.assertTrue(warm.matches(0, 'OCR adicional'))

    def test_fingerprint_detects_same_size_and_mtime_replacement(self):
        stamp = cache.source_stamp(self.pdf)
        key1 = cache.cache_key(self.pdf, stamp, {}, 'engine', 3)
        data = self.pdf.read_bytes()
        self.assertIn(b'%PDF', data)
        self.pdf.write_bytes(data.replace(b'%PDF', b'%PDo', 1))
        os.utime(self.pdf, ns=(self.pdf.stat().st_atime_ns, stamp[3]))
        updated = cache.source_stamp(self.pdf)
        self.assertEqual((stamp[2], stamp[3]), (updated[2], updated[3]))
        key2 = cache.cache_key(self.pdf, updated, {}, 'engine', 3)
        self.assertNotEqual(key1, key2)
        self.assertNotEqual(key2, cache.cache_key(self.pdf, updated, {}, 'other-engine', 3))

    def test_same_content_at_new_path_reuses_cache(self):
        cold = self.load()
        renamed = self.root / 'renamed.pdf'
        shutil.copyfile(self.pdf, renamed)
        self.pdf = renamed
        with patch.object(pymupdf.Page, 'get_text', side_effect=AssertionError('cache miss')):
            warm = self.load()
        self.assertEqual(self.snapshot(cold), self.snapshot(warm))
        self.assertEqual(len(self.archives()), 1)

    def test_truncated_archive_rebuilt(self):
        expected = self.snapshot(self.load())
        archive, = self.archives()
        archive.write_bytes(b'broken')
        self.assertEqual(self.snapshot(self.load()), expected)
        with ZipFile(archive) as zf:
            self.assertEqual(zf.testzip(), None)
        with patch.object(pymupdf.Page, 'get_text', side_effect=AssertionError('cache miss')):
            self.assertEqual(self.snapshot(self.load()), expected)

    def test_bad_page_does_not_prevent_reading(self):
        expected = self.snapshot(self.load())
        archive, = self.archives()
        with ZipFile(archive) as zf:
            comment = zf.comment
            data = {name: zf.read(name) for name in zf.namelist()}
        data['1.json'] = b'{bad-json'
        with ZipFile(archive, 'w') as zf:
            zf.comment = comment
            for name, value in data.items():
                zf.writestr(name, value)
        self.assertEqual(self.snapshot(self.load()), expected)
        self.assertFalse(archive.exists())
        self.assertEqual(self.snapshot(self.load()), expected)
        self.assertEqual(len(self.archives()), 1)

    def test_decompression_error_falls_back_to_source(self):
        expected = self.snapshot(self.load())
        archive, = self.archives()
        with patch.object(ZipFile, 'read', side_effect=CompressionError('invalid stream')):
            self.assertEqual(self.snapshot(self.load()), expected)
        self.assertFalse(archive.exists())

    def test_cache_size_limit_is_not_a_reading_limit(self):
        with patch.object(cache, 'MAX_PAGE_BYTES', 1):
            self.assertEqual(self.load().total, 3)
        self.assertEqual(self.archives(), [])
        self.assertEqual(list(self.cache.iterdir()), [])

    def test_source_change_during_cache_write_rejects_snapshot(self):
        stamp = cache.source_stamp(self.pdf)
        writer = cache.PdfStructureCache(self.pdf, stamp, {}, 'engine', 1, self.cache)
        self.addCleanup(writer.close)
        entry = {'href': 'pdf/page/0', 'html': '<p>A</p>', 'css': '',
                 'title': 'Página original 1', 'source_blocks': [('A', [('A', None)])],
                 **dict.fromkeys(cache.FLAGS, False)}
        writer.write(0, entry, {}, False)
        with self.pdf.open('ab') as f:
            f.write(b'changed')
        writer.finish()
        self.assertEqual(list(self.cache.iterdir()), [])

    def test_cache_directory_unavailable_and_cancelled(self):
        self.cache.write_text('not a directory')
        self.assertEqual(self.load().total, 3)
        self.cache.unlink()

        def cancel(i, total):
            if i:
                raise RuntimeError('cancelled')
        with self.assertRaisesRegex(RuntimeError, 'cancelled'):
            PdfReflowBook(self.pdf, progress=cancel, cache_dir=self.cache)
        self.assertEqual(list(self.cache.iterdir()), [])

    def test_disk_limit_does_not_remove_unrelated_files(self):
        self.cache.mkdir()
        unrelated = self.cache / 'library.sqlite3'
        unrelated.write_bytes(b'user data')
        old = self.cache / ('pdf-structure-v1-' + 'a'*64 + '.zip')
        old.write_bytes(b'x'*10240)
        os.utime(old, (1, 1))
        # Cap the budget after successful creation so encoding limit is not affected.
        self.load()
        archive = next(p for p in self.archives() if p != old)
        fake = object.__new__(cache.PdfStructureCache)
        fake.target = archive
        with patch.object(cache, 'MAX_CACHE_BYTES', archive.stat().st_size):
            fake.prune()
        self.assertFalse(old.exists())
        self.assertTrue(archive.exists())
        self.assertEqual(unrelated.read_bytes(), b'user data')

    def test_real_fixture_mixed_reflow_and_images(self):
        path = ROOT/'samples/PDF_misto_PR2_passo3B.pdf'
        data = json.loads((ROOT/'samples/OCR_misto_referencia_PR2_3B.json').read_text('utf8'))
        self.pdf = path
        records = {int(k): v for k, v in data.items()}
        cold = self.load(ocr_records=records)
        self.assertEqual(cold.mixed_pages, [2])
        self.assertEqual(cold.table_pages, [3])
        self.assertEqual(cold.visual_fallback_pages, [4, 6])
        with patch.object(pymupdf.Page, 'get_text', side_effect=AssertionError('cache miss')):
            warm = self.load(ocr_records=records)
        self.assertEqual(self.snapshot(cold), self.snapshot(warm))
        for book in (cold, warm):
            self.assertTrue(book.matches(2, 'Texto reconhecido pelo OCR'))
            for name in book.package.images:
                self.assertFalse(book.package.image(name).isNull())
            book.reflow(('Arial', 28), margin='wide', alignment='left')
        self.assertEqual(self.snapshot(cold), self.snapshot(warm))


if __name__ == '__main__':
    unittest.main()
