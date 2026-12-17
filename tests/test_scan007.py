"""Real event loop, temporary library and controlled filesystem delays."""
import os
import subprocess
import sys
import unittest


class ScanTests(unittest.TestCase):
    def test_switch_and_shutdown(self):
        subprocess.run([sys.executable, '-m', 'tests.test_scan007'], check=True,
                       env=dict(os.environ, QT_QPA_PLATFORM='offscreen'), timeout=30)


if __name__ == '__main__':
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from threading import Event, get_ident
    from time import monotonic, sleep
    from unittest.mock import patch
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
    from reader_comix.legacy_app import Reader
    from reader_comix.ui.scan import scan_library

    app = QApplication([])
    main_thread = get_ident()
    with TemporaryDirectory() as td:
        root = Path(td).resolve()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, td)
        w = Reader(root/'library.db')
        h = w.home
        h.poll.stop()
        old, new = root/'old', root/'new'
        old.mkdir()
        new.mkdir()
        for name in ('10.cbz', '2.CBZ', 'ignore.txt'):
            (new/name).touch()
        started, release = Event(), Event()

        def delayed(folder, *args):
            assert get_ident() != main_thread
            if folder == str(old):
                started.set()
                assert release.wait(5)
            return scan_library(folder, *args)

        with patch('reader_comix.ui.home.scan_library', delayed):
            h.folder = str(old)
            h.rescan()
            assert started.wait(3)
            token = h._scan_cancel
            h.poll.timeout.emit()
            assert h._scan_cancel is token
            h.folder = str(new)
            h.current_dir = new
            h.rescan()
            assert token.is_set()
            release.set()
            end = monotonic()+5
            while h._scan_future is not None and monotonic() < end:
                app.processEvents()
                sleep(.001)
            assert h.files == [w.library.key(new/n) for n in ('2.CBZ','10.cbz')]
            assert set(h.queue) == set(h.files)
            started.clear()
            release.clear()
            h.folder = str(old)
            h.current_dir = old
            h.rescan()
            assert started.wait(3)
            token, future = h._scan_cancel, h._scan_future
            w.close()
            release.set()
            assert token.is_set() and not h._scan_timer.isActive()
            assert future.result(timeout=3) is None
