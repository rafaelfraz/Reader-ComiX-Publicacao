"""Single entrypoint used by the desktop UI to open book formats."""

from pathlib import Path
from .comic import ComicArchive
from .epub import EpubBook, EpubFixedLayout
from .pdf import PdfBook, FixedEpubBook



TEXT_BOOKS = (PdfBook, EpubBook)


def open_document(path, progress=None, ocr_records=None):
    if Path(path).suffix.lower() == '.epub':
        try:
            return EpubBook(path, progress)
        except EpubFixedLayout:
            return FixedEpubBook(path)
    with open(path, 'rb') as stream:
        prefix = stream.read(1024)
    if Path(path).suffix.lower() == '.pdf' or prefix.lstrip().startswith(b'%PDF-'):
        return PdfBook(path,ocr_records)
    return ComicArchive(path)
