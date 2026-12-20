"""Scenarios using public Python interfaces in Reader.ComiX 2.1.0."""
import argparse
import hashlib
import json
import statistics
import sys
import time
from pathlib import Path


def emit(**metrics):
    print('BENCH_METRICS '+json.dumps(metrics))


def archive(args):
    from reader_comix.formats.comic import ComicArchive
    start = time.perf_counter()
    book = ComicArchive(str(args.fixture))
    opened = time.perf_counter()
    try:
        assert book.pages
        timings = []
        count = min(len(book.pages), 100)
        for n in range(count):
            t = time.perf_counter()
            result = book.read_page_bytes(n)
            assert result
            timings.append((time.perf_counter()-t)*1000)
        emit(open_ms=(opened-start)*1000, read_100_or_less_ms=sum(timings),
             page_read_median_ms=statistics.median(timings))
    finally:
        book.close()


def render(args):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt
    from reader_comix.formats.comic import ComicArchive
    from reader_comix.reading.filters import filter_pixmap
    app = QApplication([])
    book = ComicArchive(str(args.fixture))
    try:
        timings, filtered = [], []
        for n in range(min(len(book.pages), 30)):
            t = time.perf_counter()
            pix = book.pixmap(n)
            assert not pix.isNull()
            shown = pix.scaled(1920, 1080, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
            assert not shown.isNull()
            timings.append((time.perf_counter()-t)*1000)
            t = time.perf_counter()
            processed = filter_pixmap(shown, 'dark', 100)
            assert not processed.isNull()
            filtered.append((time.perf_counter()-t)*1000)
            app.processEvents()
        emit(page_decode_scale_median_ms=statistics.median(timings),
             filter_median_ms=statistics.median(filtered))
    finally:
        book.close()


def library(args):
    from reader_comix.storage.library import Library, StorageRuntime
    runtime = StorageRuntime(document_fingerprint=lambda _: 'synthetic',
                             validate_configuration=lambda d: d, pdf_reflow_type=object,
                             reading_fonts=('Arial',), reading_sizes=(12,),
                             reading_themes={}, reading_margins={}, reading_alignments={}, filters={})
    db = Library(args.temp/'library.db', runtime=runtime)
    try:
        # Populate using schema's stable API, one transaction. Population is
        # not timed as an import benchmark (no physical book scanning).
        db.db.executemany('INSERT INTO books(path,title,total,book_id) VALUES (?,?,?,?)',
                          [(f'book-{i}.cbz', f'Book {i}', 200, f'id-{i}') for i in range(10000)])
        db.db.commit()
        timings = []
        for _ in range(30):
            t = time.perf_counter()
            rows = db.books()
            assert len(rows) == 10000
            timings.append((time.perf_counter()-t)*1000)
        assert db.db.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
        emit(books_query_median_ms=statistics.median(timings))
    finally:
        db.db.close()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('scenario', choices=['archive','render','library'])
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--fixture', type=Path, required=True)
    p.add_argument('--temp', type=Path, required=True)
    a = p.parse_args()
    sys.path.insert(0, str(a.root.resolve()))
    globals()[a.scenario](a)
