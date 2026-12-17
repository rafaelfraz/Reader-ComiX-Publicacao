"""PERF-003: actual ContinuousView raster loading at 1280x800 (Qt offscreen)."""
import argparse
import json
from pathlib import Path
import statistics
import sys
import time
from zipfile import ZipFile

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import QApplication


def native_size(data):
    device = QBuffer()
    device.setData(QByteArray(data))
    device.open(QIODevice.OpenModeFlag.ReadOnly)
    size = QImageReader(device).size()
    if not size.isValid():
        raise AssertionError('Invalid image dimensions')
    return size.width(), size.height()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('fixture', type=Path)
    p.add_argument('--out', type=Path)
    a = p.parse_args()
    sys.path.insert(0, str(a.root.resolve()))
    from reader_comix.ui.widgets import ContinuousView
    from reader_comix.formats.comic import ComicArchive

    with ZipFile(a.fixture) as source:
        names = sorted(source.namelist())
        if len(names) != 6:
            raise ValueError('Fixture must have six pages')
        expected = [native_size(source.read(name)) for name in names]

    app = QApplication([])
    view = ContinuousView()
    view.transform = lambda pixmap, index: pixmap
    view.resize(1280, 800)
    view.show()
    app.processEvents()
    book = ComicArchive(str(a.fixture))
    cache_peak = 0
    records = []
    try:
        start = time.perf_counter()
        view.attach(book, 0, 0.0, 'page', 1.0)
        view.loader.stop()
        for index in range(6):
            tick = time.perf_counter()
            view.jump(index, 0.0, smooth=False)
            view.loader.stop()
            for _ in range(20):
                signature = (tuple(view.cache), tuple(view.sizes), frozenset(view.skipped_prefetch))
                view.load_nearby()
                view.loader.stop()
                cache_peak = max(cache_peak, sum(p.width()*p.height()*4 for p in view.cache.values()))
                new_signature = (tuple(view.cache), tuple(view.sizes), frozenset(view.skipped_prefetch))
                if new_signature == signature:
                    break
            else:
                raise AssertionError('Real loader did not settle')
            if view.errors:
                raise AssertionError(f'Loader errors: {view.errors}')
            if index not in view.cache:
                raise AssertionError(f'Missing cache page {index}')
            view.viewport().repaint()
            app.processEvents()
            elapsed = (time.perf_counter()-tick)*1000
            if tuple(view.sizes[index]) != expected[index]:
                raise AssertionError(f'Native dimensions changed: {view.sizes[index]} vs {expected[index]}')
            pixmap = view.cache[index]
            if pixmap.isNull():
                raise AssertionError(f'Empty raster {index}')
            dimensions = pixmap.width(), pixmap.height()
            # Verify the center of the real painted page matches corresponding
            # cache color, with a tolerance for interpolation/rounding.
            vw, vh = view.viewport().width(), view.viewport().height()
            w, h = view.widths[index], view.heights[index]
            x = max(8,(vw-w)//2)-view.horizontalScrollBar().value()+w//2
            y = view.tops[index]-view.verticalScrollBar().value()+h//2
            if not (0 <= x < vw and 0 <= y < vh):
                raise AssertionError(f'Page center not displayed: {index}, {x},{y}')
            screenshot = view.viewport().grab().toImage()
            actual = screenshot.pixelColor(x,y)
            source_color = pixmap.toImage().pixelColor(dimensions[0]//2, dimensions[1]//2)
            if max(abs(actual.red()-source_color.red()), abs(actual.green()-source_color.green()),
                   abs(actual.blue()-source_color.blue())) > 12:
                raise AssertionError(f'Display pixel mismatch: page {index}')
            records.append({'index':index,'native_dimensions':expected[index], 'cached_dimensions':dimensions,
                            'display_dimensions':[w,h], 'load_repaint_ms':elapsed})
            del pixmap, screenshot
        total_ms = (time.perf_counter()-start)*1000
    finally:
        view.detach()
        book.close()
        view.close()
        app.processEvents()
    metrics = {'page_load_repaint_median_ms': statistics.median(r['load_repaint_ms'] for r in records),
               'page_load_repaint_max_ms': max(r['load_repaint_ms'] for r in records),
               'sequence_including_display_checks_ms':total_ms, 'peak_cache_bytes':cache_peak}
    result = {'window':[1280,800], 'page_records':records,'metrics':metrics}
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(result, indent=2), encoding='utf8')
    print('BENCH_METRICS '+json.dumps(metrics))
    print('Verified 6 native dimensions and real painted viewport pixels')


if __name__ == '__main__':
    main()
