"""Qt integration, isolated database, generated files only."""
import os
import subprocess
import sys
import unittest


class Covers005(unittest.TestCase):
    def test_covers(self):
        subprocess.run([sys.executable, '-m', 'tests.test_covers005'], check=True,
                       env=dict(os.environ, QT_QPA_PLATFORM='offscreen'), timeout=45)


if __name__ == '__main__':
    import hashlib
    from io import BytesIO
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from zipfile import ZipFile
    from PIL import Image
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtWidgets import QApplication
    from reader_comix.legacy_app import Reader
    from reader_comix.ui.cover_workers import TrimCovers

    def make(path, fmt):
        buf = BytesIO()
        if fmt == 'PNG':
            Image.new('RGBA', (400,500), (255,0,0,90)).save(buf, fmt)
        else:
            Image.new('RGB', (1600,2400), 'blue').save(buf, fmt)
        with ZipFile(path,'w') as archive:
            archive.writestr('cover.'+fmt.lower(),buf.getvalue())
        return path.read_bytes()

    app = QApplication([])
    with TemporaryDirectory() as td:
        root = Path(td).resolve()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat,QSettings.Scope.UserScope,td)
        w = Reader(root/'library.db')
        w.show()
        h = w.home
        key = w.library.key
        h.poll.stop()
        books = root/'books'
        books.mkdir()
        a,b = books/'1.cbz',books/'2.cbz'
        first = make(a,'PNG')
        second = make(b,'JPEG')
        def scan():
            h.rescan()
            h._scan_future.result(timeout=5)
            h._finish_scan()
        h.folder = str(books)
        h.current_dir = books
        scan()
        h.shelf.index(1).data(Qt.ItemDataRole.DecorationRole)
        assert next(iter(h.queue)) == key(b)
        def drain():
            for _ in range(10):
                h.loader.stop()
                if not h.queue and not h._worker_active:
                    return
                h.load_cover()
                assert h._cover_pool.waitForDone(5000)
                app.processEvents()
            raise AssertionError('queue did not finish')
        drain()
        def cover(p):
            return Path(h._covers[key(p)]['cover'])
        old = cover(a)
        with Image.open(old) as img:
            assert img.format=='PNG' and img.convert('RGBA').getpixel((10,10))[3]==90
        assert cover(b).suffix=='.jpg' and a.read_bytes()==first and b.read_bytes()==second
        scan()
        assert not h.queue
        make(a,'JPEG')
        scan()
        assert list(h.queue)==[key(a)]
        drain()
        assert cover(a).is_file() and not old.exists()
        spare = h.cache_dir/'mine.png'
        spare.write_bytes(b'keep')
        outside = root/(hashlib.sha256(b'outside').hexdigest()+'.png')
        outside.write_bytes(b'keep')
        records = [(key(p),str(cover(p))) for p in (a,b)]
        records.extend([('mine',str(spare)),('outside',str(outside))])
        TrimCovers(h.cache_dir, records, {key(a)}, 1).run()
        assert cover(a).exists() and not cover(b).exists()
        assert spare.exists() and outside.exists() and b.read_bytes()==second
        scan()
        assert list(h.queue)==[key(b)]
        drain()
        assert cover(b).exists() and not list(h.cache_dir.glob('*.tmp.*'))
        w.close()
