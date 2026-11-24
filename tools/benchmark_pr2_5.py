# Benchmark de diagnostico da implementacao conservadora Passo 5B.
# NAO se compare diretamente com resultados antigos de Passo 5,
# porque as otimizacoes do RangeReader foram revertidas por seguranca.
"""Microbenchmark reproducible, SEM conta Google/Qt, para o Pré-Release 2.

Mede unicamente a leitura de intervalos de bytes locais. Não extrapolar os
resultados para o tempo de rede, decodificação de imagens ou interface Windows.

Uso: py tools/benchmark_pr2_5.py
"""
from __future__ import annotations
import json
import statistics
import time
import tracemalloc
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from reader_comix.cloud.ranges import RangeReader

DATA = bytes(range(256)) * (8 * 1024 * 1024 // 256)


def sample(case, repetitions=4):
    times, peaks = [], []
    for _ in range(repetitions):
        r = RangeReader(len(DATA), lambda a, b: DATA[a:b+1])
        tracemalloc.start()
        t0 = time.perf_counter()
        try:
            if case == 'read_pequeno':
                for i in range(16000):
                    r.seek((i * 937) % (3 * 1024 * 1024))
                    data = r.read(64)
                    assert len(data) == 64
            elif case == 'readinto_pequeno':
                buf = bytearray(64)
                for i in range(16000):
                    r.seek((i * 937) % (3 * 1024 * 1024))
                    count = r.readinto(buf)
                    assert count == 64
            elif case == 'readinto_grande':
                buf = bytearray(4 * 1024 * 1024)
                r.seek(1024)
                assert r.readinto(buf) == len(buf)
                assert buf[:8] == DATA[1024:1032]
            else:
                raise AssertionError(case)
        finally:
            elapsed = time.perf_counter() - t0
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            r.close()
        times.append(elapsed)
        peaks.append(peak)
    return {'mediana_ms': round(statistics.median(times)*1000,2),
            'pico_tracemalloc_mib':round(max(peaks)/1048576,2)}


def main():
    result = {name:sample(name) for name in (
        'read_pequeno', 'readinto_pequeno', 'readinto_grande')}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
