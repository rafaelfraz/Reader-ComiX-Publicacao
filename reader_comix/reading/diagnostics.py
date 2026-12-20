"""Opt-in, local-only timings. No document names, text or paths."""
import os
import time
import json
from functools import wraps
from pathlib import Path


def memory():
    if os.name != 'nt':
        return {}
    import ctypes as c
    class Counters(c.Structure):
        _fields_ = [('cb', c.c_uint32), ('faults', c.c_uint32),
                    ('peak', c.c_size_t), ('rss', c.c_size_t),
                    ('other', c.c_size_t * 6), ('private', c.c_size_t)]
    data = Counters()
    data.cb = c.sizeof(data)
    if c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1), c.byref(data), data.cb):
        return dict(rss=data.rss, peak=data.peak, private=data.private)
    return {}


def measured(fn):
    if os.getenv('CMX_DIAGNOSTICS') != '1':
        return fn
    @wraps(fn)
    def run(self, *args, **kwargs):
        start = time.perf_counter()
        status = 'exception'
        try:
            result = fn(self, *args, **kwargs)
            status = 'rejected' if result is False else 'returned'
            return result
        finally:
            try:
                record = dict(operation=fn.__name__, time=time.time(), status=status,
                              elapsed_ms=round((time.perf_counter()-start)*1000, 3),
                              backend=getattr(self, '_backend', 'python'), **memory())
                folder = Path(os.environ['LOCALAPPDATA']) / 'CMX-Diagnostics'
                folder.mkdir(exist_ok=True, parents=True)
                path = folder / ('reader-%d.jsonl' % os.getpid())
                if path.exists() and path.stat().st_size > 2_000_000:
                    path.replace(path.with_suffix('.previous'))
                with path.open('a', encoding='utf8') as log:
                    log.write(json.dumps(record)+'\n')
            except Exception:
                pass  # Never mask a reading or shutdown error.
    return run
