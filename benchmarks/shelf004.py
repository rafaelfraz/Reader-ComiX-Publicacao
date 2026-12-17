"""PERF-004: real Qt LibraryHome population and navigation of 10k synthetic books."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from types import SimpleNamespace

import psutil
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication, QAbstractItemView, QMenu, QWidget


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('--books', type=int, default=10000)
    p.add_argument('--out', type=Path)
    a = p.parse_args()
    if a.books < 2:
        p.error('At least two books required')
    sys.path.insert(0, str(a.root.resolve()))
    from reader_comix.ui.home import LibraryHome

    app = QApplication([])
    process = psutil.Process()
    rss_samples = []
    metrics = {}
    def checkpoint():
        rss_samples.append(process.memory_info().rss)
    def timed(name, fn):
        t = time.perf_counter()
        fn()
        app.processEvents()
        metrics[name] = (time.perf_counter()-t)*1000
        checkpoint()
    with tempfile.TemporaryDirectory(prefix='shelf004-') as d:
        root = Path(d)
        settings = root/'settings'
        settings.mkdir()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(settings))
        library_root = root/'books'
        library_root.mkdir()
        db_path = root/'library.sqlite3'
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute('CREATE TABLE books(path TEXT PRIMARY KEY, page INTEGER, total INTEGER)')
        conn.commit()

        class Reader(QWidget):
            def __init__(self):
                super().__init__()
                self.library = SimpleNamespace(path=db_path, db=conn)
                self.brand_menu = QMenu(self)
                self.closed = False
                self.opened_path = None
            def choose_file(self): pass
            def open_drive(self): pass
            def open_book(self, path): self.opened_path = path

        reader = Reader()
        home = LibraryHome(reader)
        home.resize(1280, 800)
        home.show()
        app.processEvents()
        home.loader.stop()
        home.poll.stop()
        home.folder = str(library_root)
        home.current_dir = library_root
        home.files = [str(library_root/f'Comic_{i:05d}.cbz') for i in range(a.books)]
        home.directories = []
        grid = home.grid
        checkpoint()
        try:
            timed('populate_ms', home.populate)
            model = grid.model()
            if model.rowCount() != a.books+1:
                raise AssertionError(f'Expected {a.books+1} entries, got {model.rowCount()}')
            expected_path = home.files[-1]
            last = model.index(a.books-1, 0)
            if model.data(last, Qt.ItemDataRole.UserRole) != expected_path:
                raise AssertionError('Last book path mismatch')
            def scroll():
                grid.scrollTo(last, QAbstractItemView.ScrollHint.PositionAtCenter)
            timed('scroll_last_ms', scroll)
            if not grid.visualRect(last).intersects(grid.viewport().rect()):
                raise AssertionError('Last book not visible after scroll')
            timed('selection_ms', lambda: grid.setCurrentIndex(last))
            if grid.currentIndex() != last or home.title.text() != model.data(last, Qt.ItemDataRole.DisplayRole):
                raise AssertionError('Current index or details title not synchronized')
            if not home.open_button.isEnabled():
                raise AssertionError('Selected book cannot be opened')
            home.open_selected()
            if reader.opened_path != expected_path:
                raise AssertionError('Open selected path mismatch')

            query = f'comic_{a.books-1:05d}'
            timed('search_ms', lambda: home.search.setText(query))
            model = grid.model()
            if model.rowCount() != 2:
                raise AssertionError(f'Expected one match + add tile, got {model.rowCount()}')
            if model.data(model.index(0,0), Qt.ItemDataRole.UserRole) != expected_path:
                raise AssertionError('Search result mismatch')
            timed('clear_search_ms', home.search.clear)
            model = grid.model()
            if model.rowCount() != a.books+1:
                raise AssertionError('Clear search lost items')
            selected = grid.currentIndex()
            if model.data(selected, Qt.ItemDataRole.UserRole) != expected_path:
                raise AssertionError('Selection lost after clearing search')
            metrics['peak_checkpoint_rss_bytes'] = max(rss_samples)
        finally:
            home.loader.stop()
            home.poll.stop()
            home.close()
            reader.close()
            app.processEvents()
            conn.close()
    result = {'books':a.books, 'window':[1280,800], 'rss_checkpoint_bytes':rss_samples,
              'metrics':metrics, 'verified':['row count','scroll to last','selection details',
                                            'open path','search result','selection maintained']}
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(result,indent=2),'utf8')
    print('BENCH_METRICS '+json.dumps(metrics))
    print(f'Verified {a.books} synthetic books and row count, scroll, selection, search and opening')


if __name__ == '__main__':
    main()
