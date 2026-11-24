"""CBZ archive and page-ordering tests with no Qt requirement."""
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from reader_comix.formats.comic import ComicArchive, natural_key
from reader_comix.formats.common import document_fingerprint


class ComicArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def make_archive(self, files):
        name = self.root / "quadrinho.cbz"
        with ZipFile(name, "w") as output:
            for filename, payload in files.items():
                output.writestr(filename, payload)
        return name

    def test_natural_order_and_ignore_hidden_entries(self):
        filename = self.make_archive({
            "pages/page10.png": b"10",
            "pages/page2.png": b"02",
            "pages/page1.jpg": b"01",
            "__MACOSX/._page00.png": b"metadata",
            ".hidden/image.png": b"metadata",
            "pages/notes.txt": b"notes",
        })
        archive = ComicArchive(filename)
        self.addCleanup(archive.close)
        self.assertEqual([part.filename for part in archive.pages],
                         ["pages/page1.jpg", "pages/page2.png", "pages/page10.png"])
        self.assertFalse(archive.is_rar)

    def test_reject_unsupported_or_empty_archive(self):
        filename = self.make_archive({"README.txt": b"Only text"})
        with self.assertRaisesRegex(ValueError, "não contém imagens"):
            ComicArchive(filename)
        badfile = self.root / "not-a-comic.cbr"
        badfile.write_bytes(b"not a rar archive")
        with self.assertRaisesRegex(ValueError, "não é um ZIP/CBZ ou RAR/CBR válido"):
            ComicArchive(badfile)

    def test_document_fingerprint_is_stable(self):
        file = self.root / "book.pdf"
        file.write_bytes(b"Same bytes in any folder")
        self.assertEqual(document_fingerprint(file), document_fingerprint(file))
        original = document_fingerprint(file)
        file.write_bytes(b"Different bytes")
        self.assertNotEqual(original, document_fingerprint(file))

    def test_natural_key(self):
        self.assertLess(natural_key("page2.png"), natural_key("page10.png"))


if __name__ == "__main__":
    unittest.main()
