"""Single-worker filesystem scan with a disposable, independent SQLite index."""
from collections import OrderedDict
from contextlib import closing
import os
from pathlib import Path
import sqlite3

from ..formats.comic import natural_key


class ScanIndex:
    def __init__(self, path):
        self.path = path
        self.root = self.books = self.stamps = None

    def update(self, root, stamps, cancel):
        """Reconcile only complete scans. Never delete library or cover records."""
        with closing(sqlite3.connect(self.path, timeout=.1)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS files(
                root TEXT, path TEXT, stamp TEXT, PRIMARY KEY(root,path)) WITHOUT ROWID""")
            previous = dict(db.execute('SELECT path,stamp FROM files WHERE root=?', (root,)))
            changed = [(root, path, stamp) for path, stamp in stamps.items()
                       if previous.get(path) != stamp]
            removed = [(root, path) for path in previous.keys() - stamps.keys()]
            for sql, rows in (
                ('INSERT OR REPLACE INTO files VALUES(?,?,?)', changed),
                ('DELETE FROM files WHERE root=? AND path=?', removed),
            ):
                for start in range(0, len(rows), 256):
                    if cancel.is_set():
                        db.rollback()
                        return
                    db.executemany(sql, rows[start:start+256])
            if cancel.is_set():
                db.rollback()


def scan_library(folder, extensions, covers, key, cancel, index=None):
    root_dir = Path(folder).resolve()
    if cancel.is_set() or not root_dir.is_dir():
        return None
    stamps, folders, pending = {}, [], [root_dir]
    queue = OrderedDict()
    failed = False
    while pending:
        directory = pending.pop()
        try:
            # Resolve each parent once, retaining Library.key's platform casing.
            parent = key(directory)
            with os.scandir(directory) as entries:
                for entry in entries:
                    if cancel.is_set():
                        return None
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            if hasattr(entry, 'is_junction') and entry.is_junction():
                                continue
                            child = Path(entry.path)
                            folders.append(child)
                            pending.append(child)
                            continue
                        if os.path.splitext(entry.name)[1].lower() not in extensions:
                            continue
                        stat = entry.stat(follow_symlinks=False)
                        source = os.path.join(parent, os.path.normcase(entry.name))
                        stamp = f'{stat.st_mtime_ns}:{stat.st_size}'
                        stamps[source] = stamp
                        cached = covers.get(source)
                        if (cached is None or cached['stamp'] != stamp or
                                (not cached['error'] and not os.path.isfile(cached['cover']))):
                            queue[source] = stamp
                    except OSError:
                        failed = True
        except OSError:
            failed = True
    if cancel.is_set():
        return None
    if index and index.root == root_dir and stamps.keys() == index.stamps.keys():
        books = list(index.books)
    else:
        books = sorted(stamps, key=lambda p: natural_key(os.path.basename(p)))
    folders.sort(key=lambda p: natural_key(str(p.relative_to(root_dir))))
    if not root_dir.is_dir():
        return None
    if index and not failed and (index.root != root_dir or index.stamps != stamps
                                 or not index.path.is_file()):
        try:
            index.update(str(root_dir), stamps, cancel)
        except sqlite3.Error:
            pass  # A locked or unavailable cache must not block manual scanning.
        else:
            if not cancel.is_set():
                index.root, index.books, index.stamps = root_dir, books, stamps
    if cancel.is_set():
        return None
    return root_dir, books, folders, queue, failed
