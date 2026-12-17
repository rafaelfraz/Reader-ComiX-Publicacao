"""Filesystem-only work. No Qt objects or live database connections."""
from collections import OrderedDict
import os
from pathlib import Path

from ..formats.comic import natural_key


def scan_library(folder, extensions, covers, key, cancel):
    root_dir = Path(folder).resolve()
    if not root_dir.is_dir():
        return None
    books, folders, failures = [], [], []
    queue = OrderedDict()
    for root, dirs, files in os.walk(root_dir, followlinks=False, onerror=failures.append):
        if cancel.is_set():
            return None
        for name in dirs[:]:
            if cancel.is_set():
                return None
            path = Path(root, name)
            if path.is_symlink():
                dirs.remove(name)
            else:
                folders.append(path)
        for name in files:
            if cancel.is_set():
                return None
            path = Path(root, name)
            if path.suffix.lower() not in extensions or path.is_symlink():
                continue
            try:
                stat = path.stat()
                source = key(path)
            except OSError:
                continue
            stamp = f'{stat.st_mtime_ns}:{stat.st_size}'
            books.append(source)
            cached = covers.get(source)
            if (cached is None or cached['stamp'] != stamp or
                    (not cached['error'] and not Path(cached['cover']).is_file())):
                queue[source] = stamp
    if cancel.is_set():
        return None
    books.sort(key=lambda p: natural_key(Path(p).name))
    folders.sort(key=lambda p: natural_key(str(p.relative_to(root_dir))))
    return root_dir, books, folders, queue, bool(failures)
