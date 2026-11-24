r"""Independent microbenchmark: previous per-book SQLite lookups vs indexed scan.

Run on Windows: .\.venv\Scripts\python.exe tools\benchmark_metadata.py
This is synthetic and does NOT measure actual GUI, image rendering, or hardware memory.
"""
import sqlite3
from statistics import median
from time import perf_counter

COUNT = 2500
REPEATS = 7

db = sqlite3.connect(':memory:')
db.row_factory = sqlite3.Row
db.execute('CREATE TABLE cover_cache (path TEXT PRIMARY KEY, stamp TEXT, cover TEXT, error TEXT)')
db.execute('CREATE TABLE books (path TEXT PRIMARY KEY, page INTEGER, total INTEGER)')
paths = [f'C:/Biblioteca/Vol_{i:05d}.cbz' for i in range(COUNT)]
db.executemany('INSERT INTO cover_cache VALUES (?, ?, ?, ?)',
               [(path, 'stamp', path + '.png', '') for path in paths])
db.executemany('INSERT INTO books VALUES (?, ?, ?)',
               [(path, 4, 28) for path in paths])
db.commit()


def legacy():
    for path in paths:
        # Old rescan() and decorate(): 3 queries per title.
        db.execute('SELECT * FROM cover_cache WHERE path=?', (path,)).fetchone()
        db.execute('SELECT * FROM books WHERE path=?', (path,)).fetchone()
        db.execute('SELECT * FROM cover_cache WHERE path=?', (path,)).fetchone()


def optimized():
    covers = {r['path']: r for r in db.execute('SELECT * FROM cover_cache')}
    books = {r['path']: r for r in db.execute('SELECT * FROM books')}
    for path in paths:
        a, b = covers.get(path), books.get(path)
        assert a and b


def measure(fn):
    times = []
    for _ in range(REPEATS):
        start = perf_counter()
        fn()
        times.append((perf_counter() - start) * 1000)
    return median(times)


if __name__ == '__main__':
    old, new = measure(legacy), measure(optimized)
    print(f'Simulação SQLite: {COUNT} títulos, mediana de {REPEATS} repetições')
    print(f'Etapa 2C (consultas individuais): {old:.2f} ms | ~{COUNT * 3} SELECTs')
    print(f'Etapa 3 (índices temporários):   {new:.2f} ms | 2 SELECTs')
    print(f'Razão de tempo (microteste):     {old / new:.2f}x')
    print('Não representa o tempo total da Home: disco, capas, Qt e GPU não estão incluídos.')
