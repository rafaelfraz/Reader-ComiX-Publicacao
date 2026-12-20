"""Measure Qt timer deadlines while scanning and switching local libraries."""
import json
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter as now, sleep
from zipfile import ZipFile
from io import BytesIO

from PIL import Image
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtWidgets import QApplication


def p95(samples):
    return sorted(samples)[math.ceil(.95 * len(samples))-1]


def main():
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    from reader_comix.legacy_app import Reader
    from reader_comix.formats.comic import ComicArchive
    app = QApplication([])
    with TemporaryDirectory() as td:
        root = Path(td).resolve()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, td)
        large, small = root/'large', root/'small'
        large.mkdir()
        small.mkdir()
        buf = BytesIO()
        Image.new('RGB', (400, 600), 'blue').save(buf, 'JPEG')
        data = buf.getvalue()
        example = small/'test.cbz'
        with ZipFile(example, 'w') as z:
            for i in range(10):
                z.writestr(f'{i}.jpg', data)
        for i in range(3000):
            target = large/f'{i}.cbz'
            try:
                os.link(example, target)
            except OSError:  # e.g. NTFS link limit
                target.write_bytes(example.read_bytes())
        w = Reader(root/'library.db')
        h = w.home
        h.poll.stop()
        book = ComicArchive(example)
        timer = QTimer()
        timer.setTimerType(Qt.TimerType.PreciseTimer)
        interval = .005
        lags, reads, errors = [], [], []

        def tick():
            nonlocal due
            start = now()
            while due <= start:
                lags.append((start-due)*1000)
                due += interval
            try:
                if book.read_page_bytes(len(reads)%10) != data:
                    errors.append('page mismatch')
            except Exception as exc:
                errors.append(repr(exc))
            reads.append((now()-start)*1000)

        def scan(folder):
            h.folder = str(folder)
            h.current_dir = folder
            h.rescan()

        def wait(count):
            deadline = now()+20
            while len(h.files) != count or getattr(h, '_scan_future', None) is not None:
                if now() > deadline:
                    raise TimeoutError(len(h.files))
                app.processEvents()
                sleep(.001)
            h.loader.stop()
            assert len(h.queue) == count

        timer.timeout.connect(tick)
        start = now()
        due = start+interval
        timer.start(5)
        scan(large)
        dispatch = now()-start
        wait(3000)
        total = now()-start
        app.processEvents()
        assert len(set(h.files)) == 3000
        switch = now()
        scan(large)
        scan(small)
        wait(1)
        elapsed = now()-switch
        app.processEvents()
        timer.stop()
        assert h.files == [w.library.key(example)]
        assert reads and lags and not errors, errors
        print('BENCH_METRICS '+json.dumps(dict(
            dispatch_ms=dispatch*1000, scan_total_ms=total*1000,
            rescan_then_switch_ms=elapsed*1000, deadline_lag_p95_ms=p95(lags),
            deadline_lag_max_ms=max(lags), page_bytes_p95_ms=p95(reads), ticks=len(reads))))
        book.close()
        w.close()
        app.processEvents()


if __name__ == '__main__':
    main()
