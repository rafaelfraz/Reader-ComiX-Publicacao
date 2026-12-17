"""Temporary 10k library, Qt event deadlines, incremental changes and reconnect."""
import json
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter as now, sleep

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtWidgets import QApplication


def main():
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    from reader_comix.legacy_app import Reader

    app = QApplication([])
    with TemporaryDirectory() as td:
        root = Path(td).resolve()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, td)
        folder = root/'books'
        folder.mkdir()
        paths = []
        for i in range(100):
            sub = folder/f'Série {i}'
            sub.mkdir()
            for j in range(100):
                path = sub/f'{j}.cbz'
                path.touch()
                paths.append(path)
        window = Reader(root/'test.sqlite')
        h = window.home
        lib = window.library
        h.poll.stop()
        h.folder = str(folder)
        h.current_dir = folder
        original_key = lib.key
        key_calls = 0

        def counted_key(path):
            nonlocal key_calls
            key_calls += 1
            return original_key(path)

        lib.key = counted_key
        lib.add(paths[-1], 20)
        lib.save(paths[-1], 5, True, 1.0)
        lib.toggle_mark(paths[-1], 3)
        metrics = {}
        timer = QTimer()
        timer.setTimerType(Qt.TimerType.PreciseTimer)
        lags = []
        due = 0

        def tick():
            nonlocal due
            current = now()
            while due <= current:
                lags.append(1000*(current-due))
                due += .005

        timer.timeout.connect(tick)

        def scan(name, online=True):
            nonlocal due, key_calls
            key_calls = 0
            lags.clear()
            start = now()
            due = start+.005
            timer.start(5)
            h.rescan()
            while getattr(h, '_scan_future', None) is not None:
                if now()-start > 60:
                    raise TimeoutError(name)
                app.processEvents()
                sleep(.001)
            timer.stop()
            h.loader.stop()
            tick()
            metrics[name+'_ms'] = 1000*(now()-start)
            metrics[name+'_key_calls'] = key_calls
            if lags:
                metrics[name+'_lag_p95_ms'] = sorted(lags)[math.ceil(.95*len(lags))-1]
            if online:
                assert len(h.files) == len(paths)
                assert set(h.files) == {os.path.normcase(str(p)) for p in paths}
                assert len(h.directories) == 100
            assert lib.get(paths[-1])['page'] == 5
            assert lib.marks(paths[-1]) == [3]

        try:
            scan('cold')
            scan('warm')
            # One new, deleted, renamed and modified entry in every subfolder.
            for i in range(0, 10000, 100):
                sub = paths[i].parent
                paths[i].unlink()
                paths[i] = sub/'new.cbz'
                paths[i].touch()
                paths[i+1] = paths[i+1].rename(sub/'renamed.cbz')
                paths[i+2].write_bytes(b'updated')
            scan('changed')
            indexed = dict(h.queue)
            for path in paths[2::100]:
                stat = path.stat()
                assert indexed[original_key(path)] == f'{stat.st_mtime_ns}:{stat.st_size}'
            offline = folder.rename(root/'disconnected')
            scan('offline', online=False)
            offline.rename(folder)
            scan('reconnected')
            assert lib.db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
            index = lib.path.with_suffix('.scan.sqlite3')
            metrics['index_bytes'] = index.stat().st_size if index.exists() else 0
            if hasattr(h, '_scan_index'):
                assert metrics['index_bytes'] > 0
            print('BENCH_METRICS '+json.dumps(metrics))
        finally:
            window.close()
            app.processEvents()


if __name__ == '__main__':
    main()
