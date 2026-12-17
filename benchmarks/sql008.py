"""Profile only temporary SQLite libraries. Never touch a real user's data."""
import json
import math
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import perf_counter as now


def p95(operation, count=21):
    times = []
    for _ in range(count):
        start = now()
        operation()
        times.append((now() - start) * 1000)
    return sorted(times)[math.ceil(.95 * count) - 1]


def main():
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    from reader_comix.storage.library import Library

    with TemporaryDirectory() as td:
        root = Path(td).resolve()
        db = root / 'library.sqlite'
        lib = Library(db, runtime=None)
        metrics = {}
        rows = [(root / f'Edição {i:05d}.cbz', 200) for i in range(10000)]
        start = now()
        if hasattr(lib, 'add_many'):
            lib.add_many(rows)
        else:
            for path, total in rows:
                lib.add(path, total)
        metrics['import_10000_ms'] = (now() - start) * 1000
        # Make query order identical even if baseline commits span several seconds.
        with lib.db:
            lib.db.execute("UPDATE books SET updated='2026-01-01 00:00:00'")
        expected = lib.books()
        assert len(expected) == 10000
        target = rows[0][0]
        assert expected[0]['path'] == lib.key(target)

        def page(query=''):
            if hasattr(lib, 'books_page'):
                return lib.books_page(limit=100, query=query)
            result = lib.books()
            if query:
                result = [r for r in result if query.casefold() in r['title'].casefold()]
            return result[:100]

        def keys(items):
            return [r['path'] for r in items]

        trace = []
        lib.db.set_trace_callback(trace.append)
        first = page()
        lib.db.set_trace_callback(None)
        assert keys(first) == keys(expected[:100])
        assert keys(page('EDIÇÃO 098')) == keys(expected[9800:9900])
        if hasattr(lib, 'books_page'):
            assert keys(lib.books_page(limit=100, after=first[-1])) == keys(expected[100:200])
        for query in trace:
            if query.lstrip().upper().startswith('SELECT'):
                print('PLAN', [r[3] for r in lib.db.execute('EXPLAIN QUERY PLAN '+query)])
        metrics['first_100_p95_ms'] = p95(page)
        metrics['search_100_p95_ms'] = p95(lambda: page('EDIÇÃO 098'))
        options = (True, False, True, True)
        progress = iter(range(1, 22))

        def save():
            lib.save(target, next(progress), True, 1.25, options, (True, .5))

        metrics['progress_p95_ms'] = p95(save)
        lib.toggle_mark(target, 3)
        lib.add_highlight(target, 7, 'trecho', [], comment='nota')
        metrics['annotations_read_p95_ms'] = p95(lambda: (lib.highlights(target), lib.marks(target)))
        metrics['db_bytes'] = db.stat().st_size
        metrics['busy_timeout_ms'] = lib.db.execute('PRAGMA busy_timeout').fetchone()[0]
        print('JOURNAL', lib.db.execute('PRAGMA journal_mode').fetchone()[0])
        lib.db.close()

        reopened = Library(db, runtime=None)
        try:
            assert reopened.get(target)['page'] == 21
            assert reopened.options(target) == options
            assert reopened.scroll_position(target) == (True, .5)
            assert reopened.highlights(target)[0]['comment'] == 'nota'
            assert reopened.marks(target) == [3]
            assert reopened.db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
            assert not reopened.db.execute('PRAGMA foreign_key_check').fetchall()
        finally:
            reopened.db.close()

        # Test WAL independently on the automatic backup, never on the main library.
        snapshot = root / 'library_antes_etapa4.sqlite3'
        assert snapshot.is_file()
        con = sqlite3.connect(snapshot)
        try:
            assert con.execute('SELECT count(*) FROM books').fetchone()[0] == 10000
            assert con.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal'
            for i in range(21):
                with con:
                    con.execute('UPDATE books SET page=? WHERE path=?', (i, expected[0]['path']))
            wal = Path(str(snapshot)+'-wal')
            metrics['backup_wal_bytes'] = wal.stat().st_size
            assert con.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0] == 0
            assert wal.stat().st_size == 0
        finally:
            con.close()
        print('BENCH_METRICS '+json.dumps(metrics))


if __name__ == '__main__':
    main()
