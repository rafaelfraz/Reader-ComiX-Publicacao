"""Stored RAR4 fixture. Exercises rarfile directly, without an external unpacker."""
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import time
from unittest.mock import patch
import zlib
import rarfile
from PIL import Image


def header(kind, flags, payload):
    body = struct.pack('<BHH', kind, flags, len(payload)+7) + payload
    return struct.pack('<H', zlib.crc32(body) & 65535) + body


def generate(path):
    pages = []
    with path.open('wb') as f:
        f.write(b'Rar!\x1a\x07\x00' + header(0x73, 0, bytes(6)))
        for i in range(10):
            buf = io.BytesIO()
            Image.new('RGB', (600,900), (i*20, 50, 90)).save(buf, 'JPEG')
            data = buf.getvalue()
            pages.append(data)
            name = f'page{i}.jpg'.encode()
            info = struct.pack('<IIBIIBBHI', len(data), len(data), 2, zlib.crc32(data),
                               0x58210000, 20, 0x30, len(name), 32)
            f.write(header(0x74, 0x8000, info + name) + data)
        f.write(header(0x7b, 0, b''))
    return pages


def main():
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    from reader_comix.formats import comic
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/'sample.cbr'
        pages = generate(path)
        with patch.object(comic, 'configure_rar_backend', return_value=rarfile):
            book = comic.ComicArchive(path)
        try:
            assert book.is_rar and len(book.pages) == len(pages)
            with patch.object(book.archive, 'open', wraps=book.archive.open) as opened:
                start = time.perf_counter()
                for i in [0,1,2,1,2,1,2,9,8,9]*100:
                    if book.read_page_bytes(i) != pages[i]:
                        raise AssertionError(i)
                elapsed = (time.perf_counter()-start)*1000
                print('BENCH_METRICS '+json.dumps(dict(stored_cbr_ms=elapsed,entry_opens=opened.call_count)))
        finally:
            book.close()


if __name__ == '__main__':
    main()
