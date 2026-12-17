"""PERF-001: Qt decode, scale and offscreen repaint of twelve JPEG pages.

Fixture validation warms the OS cache. Offscreen repaint is not a real display
or hardware latency measurement. Set QT_QPA_PLATFORM=offscreen.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys
import time
from zipfile import ZipFile

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QApplication, QLabel


def decode(data):
    pixmap = QPixmap()
    if not pixmap.loadFromData(data):
        raise ValueError("Invalid fixture image")
    return pixmap


def scale(pixmap):
    return pixmap.scaled(1920, 1080, Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)


def signature(pixmap):
    image = pixmap.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
    return (image.width(), image.height(), hashlib.sha256(bytes(image.constBits())).hexdigest())


def p95(values):
    return sorted(values)[math.ceil(len(values)*.95)-1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--fixture', type=Path, required=True)
    p.add_argument('--pages', type=int, default=12)
    p.add_argument('--pause-ms', type=float, default=50)
    p.add_argument('--out', type=Path)
    a = p.parse_args()
    if a.pages < 1 or a.pause_ms < 0:
        p.error('Invalid pages or pause')
    sys.path.insert(0, str(a.root.resolve()))
    from reader_comix.formats.comic import ComicArchive

    app = QApplication([])
    label = QLabel()
    label.resize(1920, 1080)
    label.show()
    app.processEvents()
    with ZipFile(a.fixture) as source:
        names = sorted(source.namelist(), key=lambda n: int(re.fullmatch(r'page-(\d+)\.jpg', n).group(1)))
        if len(names) < a.pages:
            raise ValueError('Insufficient fixture pages')
        expected = []
        for name in names[:a.pages]:
            pix = decode(source.read(name))
            expected.append((signature(pix), signature(scale(pix))))
        del pix

    start = time.perf_counter()
    book = ComicArchive(str(a.fixture))
    open_ms = (time.perf_counter()-start)*1000
    candidate = callable(getattr(book, 'prefetch_display', None))
    timings, dispatch = [], []
    try:
        start = time.perf_counter()
        for i, reference in enumerate(expected):
            t = time.perf_counter()
            pix = book.pixmap(i)
            scaled = scale(pix)
            label.setPixmap(scaled)
            label.repaint()
            app.processEvents()
            timings.append((time.perf_counter()-t)*1000)
            if (signature(pix), signature(scaled)) != reference:
                raise AssertionError(f'Incorrect dimensions, mode or pixels on page {i+1}')
            del pix, scaled
            if i+1 < a.pages:
                t = time.perf_counter()
                getattr(book, 'prefetch_display', book.prefetch)(i+1)
                dispatch.append((time.perf_counter()-t)*1000)
                time.sleep(a.pause_ms/1000)
        sequence_ms = (time.perf_counter()-start)*1000
    finally:
        t = time.perf_counter()
        book.close()
        close_ms = (time.perf_counter()-t)*1000
    metrics = {'decode_scale_repaint_median_ms': statistics.median(timings),
               'decode_scale_repaint_p95_ms': p95(timings),
               'first_page_ms': timings[0], 'sequence_ms': sequence_ms,
               'open_ms': open_ms, 'close_ms': close_ms}
    if len(timings) > 1:
        metrics.update(subsequent_median_ms=statistics.median(timings[1:]),
                       subsequent_p95_ms=p95(timings[1:]),
                       dispatch_median_ms=statistics.median(dispatch))
    with a.fixture.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    result = {'fixture_sha256': digest, 'fixture_bytes': a.fixture.stat().st_size,
              'display_prefetch': candidate, 'pages_verified': len(timings),
              'prefetch_requests': len(dispatch), 'pause_ms': a.pause_ms,
              'read_decode_ms': timings, 'dispatch_ms': dispatch, 'metrics': metrics}
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(result, indent=2), 'utf-8')
    print('BENCH_METRICS '+json.dumps(metrics))
    print(f'Verified {len(timings)} pages, {len(dispatch)} prefetch requests; display_prefetch={candidate}')


if __name__ == '__main__':
    main()
