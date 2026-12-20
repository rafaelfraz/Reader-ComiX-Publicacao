"""PERF-002: exercise real ContinuousView cache admission/eviction.

A synthetic single-page viewport fixes the visible index, while load_nearby
and enforce_cache_budget run unchanged from each revision. FakeBook produces
real unique QPixmaps (2000x3000 or a mixed sequence); 'decodes' count book.pixmap API calls, not JPEG
codec work. Process RSS should also be captured with compare.py.
"""
import argparse
import json
from pathlib import Path
import sys
import time

from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QApplication


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', required=True, type=Path)
    p.add_argument('--moves', type=int, default=100)
    p.add_argument('--budget-mib', type=int, default=64)
    p.add_argument('--out', type=Path)
    p.add_argument('--mixed', action='store_true', help='Rotate four distinct source page sizes')
    a = p.parse_args()
    if a.moves < 2 or a.moves % 2 or a.budget_mib < 23:
        p.error('Use an even move count >=2 and budget of at least 23 MiB')
    sys.path.insert(0, str(a.root.resolve()))
    from reader_comix.ui.widgets import ContinuousView

    dimensions = [(800, 1200), (2000, 3000), (2500, 3100), (1200, 1800)] if a.mixed else [(2000, 3000)]

    class FakeBook:
        pages = list(range(a.moves//2+1))
        calls = 0
        def pixmap(self, index):
            self.calls += 1
            pixmap = QPixmap(*dimensions[index % len(dimensions)])
            pixmap.fill(QColor(index % 256, 13, 42))
            return pixmap

    class OnePageViewport(ContinuousView):
        def __init__(self):
            self.requested = 0
            self.peak_pre_enforce = 0
            super().__init__()
        def visible_indices(self):
            return [self.requested] if self.book else []
        def center_page_index(self):
            return self.requested
        def anchor(self):
            return self.requested, 0.0
        def enforce_cache_budget(self, visible):
            self.peak_pre_enforce = max(self.peak_pre_enforce, bytes_cached(self))
            return super().enforce_cache_budget(visible)

    def bytes_cached(view):
        return sum(p.width()*p.height()*4 for p in view.cache.values())

    app = QApplication([])
    view = OnePageViewport()
    view.resize(900, 1200)
    view.show()
    app.processEvents()
    book = FakeBook()
    view.cache_limit_bytes = a.budget_mib * 1024**2
    view.transform = lambda pixmap, index: pixmap
    view.attach(book, 0, 0.0, 'page', 1.0)
    view.loader.stop()
    path = list(range(a.moves//2+1)) + list(range(a.moves//2-1, -1, -1))
    hits = 0
    peak_steady = 0
    peak_entries = 0
    visits = []
    start = time.perf_counter()
    try:
        for step, target in enumerate(path):
            view.requested = target
            hit = target in view.cache
            if step:
                hits += int(hit)
            calls_before = book.calls
            # Real loader processes one missing page per event. Drain in a
            # deterministic sequence without allowing unrelated timer work.
            for _ in range(12):
                view.loader.stop()
                prev = book.calls
                view.load_nearby()
                view.loader.stop()
                peak_steady = max(peak_steady, bytes_cached(view))
                peak_entries = max(peak_entries, len(view.cache))
                if prev == book.calls:
                    break
            else:
                raise AssertionError('Loader did not reach a steady state')
            if view.errors:
                raise AssertionError(f'Loader errors: {view.errors}')
            if target not in view.cache:
                raise AssertionError(f'Visible page {target} was not retained')
            pix = view.cache[target]
            if (pix.width(), pix.height()) != dimensions[target % len(dimensions)]:
                raise AssertionError(f'Unexpected cached dimensions for visible page {target}')
            if pix.toImage().pixelColor(0, 0) != QColor(target % 256,13,42):
                raise AssertionError(f'Wrong pixel for visible page {target}')
            del pix
            visits.append({'target': target, 'hit_before_load': hit,
                           'calls': book.calls-calls_before, 'cache_bytes': bytes_cached(view)})
        sequence_ms = (time.perf_counter()-start)*1000
    finally:
        view.detach()
        view.close()
        app.processEvents()
    if peak_steady > a.budget_mib * 1024**2:
        raise AssertionError(f'Budget exceeded after loader: {peak_steady}')
    metrics = {'source_pixmap_calls': book.calls, 'visible_cache_hits': hits,
               'visible_cache_misses': a.moves-hits, 'peak_settled_cache_bytes': peak_steady,
               'peak_pre_enforce_cache_bytes': max(peak_steady, view.peak_pre_enforce),
               'peak_cache_entries': peak_entries, 'sequence_ms': sequence_ms}
    result = {'moves': a.moves, 'page_visits': len(path), 'budget_mib': a.budget_mib,
              'pixel_checks': len(visits), 'dimensions': dimensions,
              'visits': visits, 'metrics': metrics}
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print('BENCH_METRICS '+json.dumps(metrics))
    print(f'{len(visits)} visits verified; {hits}/{a.moves} target cache hits')


if __name__ == '__main__':
    main()
