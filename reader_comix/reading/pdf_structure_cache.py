"""Disposable, versioned cache of PDF analysis (not Qt layout or user data).

One archive per PDF content/OCR/engine fingerprint, written atomically only
after successful preparation. Never unpickle or extract cached paths.
"""
from base64 import b64decode, b64encode
from hashlib import sha256
from pathlib import Path
from struct import Struct, error as StructError
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile
import json
import os
import re
from zlib import error as CompressionError

# Bump whenever the analysis/HTML/coordinate algorithm changes.
SCHEMA = 1
PREFIX = f'pdf-structure-v{SCHEMA}-'
MANAGED = re.compile(r'pdf-structure-v\d+-[0-9a-f]{64}\.zip\Z')
MAX_CACHE_BYTES = 512 * 1024 * 1024
MAX_PAGE_BYTES = 64 * 1024 * 1024
MAX_DOCUMENT_BYTES = 256 * 1024 * 1024
MAX_GLYPHS = 2_000_000
MAX_IMAGES = 128 * 1024 * 1024
BOX = Struct('<Bdddd')
EMPTY_BOX = BOX.pack(0, 0, 0, 0, 0)
FLAGS = ('fallback', 'from_ocr', 'facsimile', 'mixed', 'tables')


def source_stamp(path):
    """Detect replacement or edits during preparation; failure disables cache."""
    try:
        stat = Path(path).stat()
        return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns
    except (OSError, TypeError, ValueError):
        return None


def cache_key(path, stamp, ocr_records, engine_version, page_count):
    if stamp is None or source_stamp(path) != stamp:
        return None
    h = sha256()
    # A full content digest catches same-size/same-mtime replacement and
    # allows identical files at another path to reuse analysis.
    with open(path, 'rb') as source:
        while chunk := source.read(1024 * 1024):
            h.update(chunk)
    if source_stamp(path) != stamp:
        return None
    identity = json.dumps([SCHEMA, engine_version, page_count, ocr_records],
                          sort_keys=True, ensure_ascii=True, separators=(',', ':'))
    h.update(b'\0')
    h.update(identity.encode('ascii'))
    return h.hexdigest()


def encode_page(entry, images, vector):
    # Keep exact double-precision positions without decimal JSON expansion.
    blocks = []
    for text, chars in entry['source_blocks']:
        if len(text) != len(chars):
            raise ValueError('inconsistent glyph map')
        packed = bytearray()
        for char, box in chars:
            if box is None:
                packed.extend(EMPTY_BOX)
            else:
                packed.extend(BOX.pack(1, *box))
        if any(char != expected for (char, _), expected in zip(chars, text)):
            raise ValueError('inconsistent glyph text')
        blocks.append((text, b64encode(packed).decode('ascii')))
    data = dict(entry, source_blocks=blocks)
    return json.dumps([data, {name: b64encode(image).decode('ascii')
                            for name, image in images.items()}, bool(vector)],
                      ensure_ascii=True, separators=(',', ':')).encode('ascii')


def decode_page(payload, number, first_image):
    entry, images, vector = json.loads(payload)
    if (not isinstance(entry, dict) or set(entry) !=
            {'href', 'html', 'css', 'title', 'source_blocks', *FLAGS}
            or entry['href'] != f'pdf/page/{number}'
            or entry['title'] != f'Página original {number+1}'
            or not isinstance(entry['html'], str) or entry['css'] != ''
            or any(type(entry[flag]) is not bool for flag in FLAGS)
            or type(vector) is not bool or not isinstance(images, dict)
            or not isinstance(entry['source_blocks'], list)):
        raise ValueError('invalid chapter')
    blocks, count = [], 0
    for text, encoded in entry['source_blocks']:
        if not isinstance(text, str) or not isinstance(encoded, str):
            raise ValueError('invalid glyph map')
        count += len(text)
        if count > MAX_GLYPHS:
            raise ValueError('oversize glyph map')
        packed = b64decode(encoded, validate=True)
        if len(packed) != len(text) * BOX.size:
            raise ValueError('invalid coordinate count')
        chars = []
        for char, (present, x, y, w, h) in zip(text, BOX.iter_unpack(packed)):
            if present not in (0, 1):
                raise ValueError('invalid coordinate flag')
            chars.append((char, (x, y, w, h) if present else None))
        blocks.append((text, chars))
    entry['source_blocks'] = blocks
    if list(images) != [f'image-{number}-{first_image+i}' for i in range(len(images))]:
        raise ValueError('invalid image sequence')
    images = {name: b64decode(data, validate=True) for name, data in images.items()}
    if sum(map(len, images.values())) > MAX_IMAGES:
        raise ValueError('oversize images')
    return entry, images, vector, count


class PdfStructureCache:
    """Best-effort read/write; any I/O or data failure falls back to analysis."""

    def __init__(self, path, stamp, ocr_records, engine_version, page_count, directory=None):
        self.path, self.stamp = path, stamp
        self.reader = self.writer = self.temporary = self.target = None
        self.corrupt = False
        self.total_raw = self.written = 0
        self.count = page_count
        if directory is False:
            return
        try:
            key = cache_key(path, stamp, ocr_records, engine_version, page_count)
            if not key:
                return
            root = (Path(directory) if directory is not None else
                    Path(os.environ.get('LOCALAPPDATA', str(Path.home() / '.local' / 'share')))
                    / 'CMX' / 'pdf-structure-cache')
            root.mkdir(parents=True, exist_ok=True)
            self.target = root / (PREFIX + key + '.zip')
            if not self.target.is_symlink() and self.target.is_file():
                try:
                    self.target_stamp = source_stamp(self.target)
                    if self.target.stat().st_size > MAX_DOCUMENT_BYTES:
                        raise ValueError('oversize cache')
                    self.reader = ZipFile(self.target)
                    infos = self.reader.infolist()
                    if (self.reader.comment != key.encode('ascii')
                            or sorted(i.filename for i in infos) != sorted(f'{i}.json' for i in range(page_count))
                            or any(i.file_size > MAX_PAGE_BYTES for i in infos)
                            or sum(i.file_size for i in infos) > MAX_CACHE_BYTES):
                        raise ValueError('invalid cache index')
                    return
                except (OSError, ValueError, BadZipFile, RuntimeError):
                    if self.reader:
                        self.reader.close()
                    self.reader = None
            if self.target.is_symlink():
                return
            with NamedTemporaryFile(dir=root, prefix='.pdf-structure-', suffix='.tmp',
                                    delete=False) as temp:
                self.temporary = Path(temp.name)
            self.writer = ZipFile(self.temporary, 'w', compression=ZIP_DEFLATED, compresslevel=1)
            self.writer.comment = key.encode('ascii')
        except (OSError, ValueError, TypeError, BadZipFile, RuntimeError):
            self.close()

    def read(self, number, first_image):
        if self.reader is None:
            return None
        try:
            payload = self.reader.read(f'{number}.json')
            return decode_page(payload, number, first_image)
        except (OSError, ValueError, TypeError, KeyError, OverflowError,
                BadZipFile, RuntimeError, EOFError, CompressionError):
            self.corrupt = True
            return None

    def write(self, number, entry, images, vector):
        if self.writer is None:
            return
        try:
            payload = encode_page(entry, images, vector)
            self.total_raw += len(payload)
            if len(payload) > MAX_PAGE_BYTES or self.total_raw > MAX_CACHE_BYTES:
                raise ValueError('cache limit')
            self.writer.writestr(f'{number}.json', payload)
            self.written += 1
            if self.temporary.stat().st_size > MAX_DOCUMENT_BYTES:
                raise ValueError('cache limit')
        except (OSError, ValueError, TypeError, OverflowError, RuntimeError,
                StructError, CompressionError):
            self.close()

    def finish(self):
        """Called only after complete, successful chapter preparation."""
        try:
            if source_stamp(self.path) != self.stamp:
                return
            if self.reader is not None:
                self.reader.close()
                self.reader = None
                # Delete a corrupt archive only if no concurrent opener replaced it.
                if source_stamp(self.target) == self.target_stamp:
                    if self.corrupt:
                        self.target.unlink(missing_ok=True)
                    else:
                        os.utime(self.target, None)
            if self.writer is not None:
                self.writer.close()
                self.writer = None
                if self.written == self.count and self.temporary.stat().st_size <= MAX_DOCUMENT_BYTES:
                    self.temporary.replace(self.target)
                    self.temporary = None
                    self.prune()
        except (OSError, ValueError, RuntimeError):
            pass
        finally:
            self.close()

    def prune(self):
        # Only versioned archives owned by this cache. Never touch PDFs, OCR,
        # library SQLite, annotations, or unrecognized files.
        files = []
        for file in self.target.parent.iterdir():
            if MANAGED.fullmatch(file.name) and not file.is_symlink() and file.is_file():
                try:
                    stat = file.stat()
                    files.append((stat.st_mtime_ns, stat.st_size, file))
                except OSError:
                    continue
        size = sum(item[1] for item in files)
        for _, length, file in sorted(files):
            if size <= MAX_CACHE_BYTES:
                break
            if file == self.target:
                continue
            try:
                file.unlink()
                size -= length
            except OSError:
                pass

    def close(self):
        for archive in (self.reader, self.writer):
            if archive is not None:
                try:
                    archive.close()
                except (OSError, ValueError, RuntimeError):
                    pass
        self.reader = self.writer = None
        if self.temporary is not None:
            try:
                self.temporary.unlink(missing_ok=True)
            except OSError:
                pass
            self.temporary = None
