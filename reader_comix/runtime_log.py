"""Bounded local log and allowlisted offline diagnostics."""
from io import BytesIO
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import platform
import re
import stat
import sys
from threading import RLock
from zipfile import ZipFile, ZIP_DEFLATED

from .__version__ import __version__
from .error_codes import CATALOG

LOGGER = logging.getLogger("reader_comix.runtime")
LOCK = RLock()
MAX_LOG = 512_000
MAX_ZIP = 1_600_000
NAMES = ('reader.log', 'reader.log.1', 'reader.log.2')
UNKNOWN = 'unknown'
CODES = set(CATALOG) | {'CMX-TEST-001', 'CMX-UNKNOWN-001'}
TYPES = set('Exception RuntimeError ValueError OSError PermissionError FileNotFoundError '
            'TimeoutError TypeError OperationalError DatabaseError DriveError RangeError '
            'KeyError IndexError ImportError ConnectionError BadZipFile MemoryError'.split())
START = f'APP_START version={__version__}'
PREFIX = re.compile(r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3} (?:INFO|ERROR) ')
_backend = UNKNOWN


def set_backend(value):
    global _backend
    _backend = value if value in ('python', 'python-fallback', 'rust') else UNKNOWN


def log_directory():
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "CMX" / "logs"


def _check_path(path):
    for parent in (path, *path.parents):
        if parent.is_symlink() or getattr(parent, 'is_junction', lambda: False)():
            raise OSError('Unsafe diagnostic path')


def _regular(info):
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise OSError('Invalid log')


def _event(line):
    if line == START:
        return START
    code, sep, kind = line.partition(' exception=')
    if sep and code in CODES and kind in TYPES:
        return f'{code} exception={kind}'


class _Handler(RotatingFileHandler):
    def _open(self):
        path = Path(self.baseFilename)
        _check_path(path)
        flags = os.O_APPEND | os.O_CREAT | os.O_WRONLY | getattr(os, 'O_NOFOLLOW', 0)
        fd = os.open(path, flags | getattr(os, 'O_NONBLOCK', 0), 0o600)
        try:
            _regular(os.fstat(fd))
            return os.fdopen(fd, 'a', encoding='utf-8')
        except OSError:
            os.close(fd)
            raise

    def filter(self, record):
        return not record.exc_info and not record.stack_info and bool(_event(record.getMessage()))

    def handleError(self, record):
        # Never print logging tracebacks to the user's console.
        pass


def configure_logging():
    with LOCK:
        if LOGGER.handlers:
            return
        LOGGER.propagate = False
        LOGGER.setLevel(logging.INFO)
        try:
            folder = log_directory()
            _check_path(folder)
            folder.mkdir(parents=True, exist_ok=True)
            handler = _Handler(folder / NAMES[0], maxBytes=MAX_LOG, backupCount=2, encoding='utf-8')
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        except OSError:
            LOGGER.addHandler(logging.NullHandler())
            return
        LOGGER.addHandler(handler)
        LOGGER.info(START)


def report_error(code, error):
    configure_logging()
    kind = type(error).__name__
    LOGGER.error("%s exception=%s", code if code in CODES else 'CMX-UNKNOWN-001',
                 kind if kind in TYPES else 'Exception')


def _metadata():
    core = sys.modules.get('PySide6.QtCore')
    qt = getattr(core, 'qVersion', lambda: UNKNOWN)()
    requested = os.getenv('CMX_SESSION_BACKEND', 'python')
    qpa = os.getenv('QT_QPA_PLATFORM')
    release = platform.release()
    return dict(version=__version__, python=platform.python_version(),
                platform=platform.system() if platform.system() in ('Linux', 'Darwin', 'Windows') else UNKNOWN,
                platform_release=release if re.fullmatch(r'[0-9.]{1,24}', release) else UNKNOWN,
                architecture=platform.machine() if platform.machine() in ('AMD64', 'x86_64', 'arm64', 'aarch64', 'x86', 'ARM64') else UNKNOWN,
                backend_requested=requested if requested in ('python', 'rust') else UNKNOWN,
                backend_effective=_backend, qt=qt if re.fullmatch(r'[0-9.]{1,24}', qt) else UNKNOWN,
                qpa=qpa if qpa in ('windows', 'xcb', 'wayland', 'cocoa', 'offscreen', 'minimal') else UNKNOWN,
                omitted=False)


def _read(path):
    _check_path(path)
    info = path.lstat()
    _regular(info)
    if info.st_size > MAX_LOG:
        raise OSError('Oversized log')
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
    with os.fdopen(os.open(path, flags), 'rb') as stream:
        current = os.fstat(stream.fileno())
        _regular(current)
        if not os.path.samestat(info, current):
            raise OSError('Log changed')
        raw = stream.read(MAX_LOG + 1)
    if len(raw) > MAX_LOG:
        raise OSError('Oversized log')
    clean = []
    omitted = False
    for line in raw.decode('utf-8', errors='replace').splitlines():
        event = _event(PREFIX.sub('', line)) if len(line) <= 160 else None
        if event:
            clean.append(event + '\n')
        else:
            omitted = True
    return ''.join(clean), omitted


def export_diagnostics(output):
    output = Path(output)
    metadata = _metadata()
    data = BytesIO()
    with ZipFile(data, 'w', compression=ZIP_DEFLATED) as archive:
        for name in NAMES:
            try:
                events, skipped = _read(log_directory() / name)
            except FileNotFoundError:
                continue
            except OSError:
                metadata['omitted'] = True
                continue
            metadata['omitted'] |= skipped
            if events:
                archive.writestr(name, events)
        archive.writestr('environment.json', json.dumps(metadata, indent=2))
    if data.tell() > MAX_ZIP:
        raise OSError('Oversized archive')
    _check_path(output.parent)
    stream = output.open('xb')
    try:
        with stream:
            if stream.write(data.getbuffer()) != data.tell():
                raise OSError('Incomplete archive')
    except OSError:
        output.unlink(missing_ok=True)
        raise
    if metadata['omitted'] and sys.stderr is not None:
        print('Registros não verificados foram omitidos do diagnóstico.', file=sys.stderr)
    return output


def failure(code, error):
    """Report once at the boundary. Never interpolate an exception into UI text."""
    from .error_codes import message_with_code
    message = message_with_code(code)
    report_error(code, error)
    return message


def page_failure(error):
    # Import on the error path only, keeping startup and CLI independent of Qt.
    from .cloud.ranges import RangeError
    code = 'CMX-NETWORK-001' if isinstance(error, RangeError) else 'CMX-RENDER-001'
    return failure(code, error)
