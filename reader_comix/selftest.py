"""Offline smoke checks. Each worker has a private profile and a deadline."""
import json
import os
from pathlib import Path
import shutil
import site
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp
from time import monotonic
from zipfile import ZipFile

from .__version__ import __version__
from .formats.bundled_tools import app_tools_candidates

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ('session', 'pdf', 'epub', 'cbz', 'drive-local', 'ocr')
TOTAL_SECONDS = 90
WORKER_SECONDS = 25


def require(value):
    if not value:
        raise RuntimeError('check failed')


def fixture(path):
    if path.suffix == '.pdf':
        import pymupdf
        with pymupdf.open() as doc:
            doc.new_page(width=240, height=320).insert_text((24, 60), 'Reader 123')
            doc.save(str(path))
        return
    with ZipFile(path, 'x') as archive:
        if path.suffix == '.cbz':
            from io import BytesIO
            from PIL import Image
            data = BytesIO()
            Image.new('RGB', (120, 160), 'blue').save(data, 'PNG')
            archive.writestr('001.png', data.getvalue())
            return
        archive.writestr('mimetype', 'application/epub+zip')
        archive.writestr('META-INF/container.xml', """<container version="1.0"
          xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>
          <rootfile full-path="book.opf" media-type="application/oebps-package+xml"/>
          </rootfiles></container>""")
        archive.writestr('book.opf', """<package xmlns="http://www.idpf.org/2007/opf"
          version="2.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
          <dc:identifier id="id">sample</dc:identifier><dc:title>Reader</dc:title>
          <dc:language>pt</dc:language></metadata><manifest>
          <item id="p" href="page.xhtml" media-type="application/xhtml+xml"/>
          </manifest><spine><itemref idref="p"/></spine></package>""")
        archive.writestr('page.xhtml', """<html xmlns="http://www.w3.org/1999/xhtml">
          <head><title>Reader</title></head><body><p>Reader 123</p></body></html>""")


def render(kind, folder):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QSettings, QCoreApplication, QEvent
    QSettings.setDefaultFormat(QSettings.IniFormat)
    app = QApplication([])
    require(app.platformName() == 'offscreen')
    from .formats.openers import open_document
    path = folder / ('sample.' + kind)
    fixture(path)
    book = open_document(str(path))
    try:
        require(len(book.pages) > 0)
        pix = book.pixmap(0)
        expected = (120, 160) if kind == 'cbz' else book.page_size(0)
        require(not pix.isNull() and (pix.width(), pix.height()) == expected)
    finally:
        book.close()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    require(not any(widget.isVisible() for widget in app.topLevelWidgets()))


def drive_local():
    from .cloud.drive import DriveBrowser
    from .cloud.ranges import RangeReader

    class Fake:
        def files(self):
            return self

        def list(self, **options):
            require(options['spaces'] == 'drive')
            return self

        def execute(self):
            return {'files': [{'id': 'offline_fixture_12345', 'name': 'test.pdf', 'size': '6'},
                              {'id': 'offline_fixture_12346', 'name': 'test.exe'}]}

    items, token = DriveBrowser(Fake()).list_folder()
    require(token is None and len(items) == 1 and items[0].name == 'test.pdf')
    with RangeReader(items[0].size, lambda a, b: b'abcdef'[a:b+1]) as stream:
        stream.seek(1)
        require(stream.read(3) == b'bcd')


def ocr(folder):
    bundled = app_tools_candidates('tesseract')
    exe = str(bundled[0]) if bundled else shutil.which('tesseract')
    if not exe:
        return 'skip'
    from PIL import Image, ImageDraw
    path = folder / 'ocr.png'
    image = Image.new('RGB', (500, 90), 'white')
    ImageDraw.Draw(image).text((15, 10), 'READER 123', fill='black', font_size=48)
    image.save(path)
    args = [exe, str(path), 'stdout', '-l', 'por+eng' if bundled else 'eng', '--psm', '7']
    opts = dict(timeout=8, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if bundled:
        languages = subprocess.check_output([exe, '--list-langs'], **opts).splitlines()
        require({b'por', b'eng'} <= set(languages))
    require(b'123' in subprocess.check_output(args, **opts))
    return 'pass'


def worker(kind, folder):
    from .reading.document_session import create
    from .reading.page_queue import planner, python_next
    session, actual = create()
    print(actual, flush=True)
    try:
        require(actual == os.environ['CMX_SESSION_BACKEND'])
        if kind == 'session':
            token = session.begin()
            require(session.commit(token) and session.runnable(token))
            pending = session.begin()
            require(session.abort(pending) and session.runnable(token))
            choose = planner()
            require(actual != 'rust' or choose is not python_next)
            require(choose(0, 1, 2, [0], False) == 1)
        elif kind == 'drive-local':
            drive_local()
        elif kind == 'ocr':
            if ocr(folder) == 'skip':
                return 3
        else:
            require(kind in ('pdf', 'epub', 'cbz'))
            render(kind, folder)
    finally:
        session.close()
    if kind == 'session':
        require(not session.current(token))
    return 0


def probe(kind, folder, backend, timeout):
    env = os.environ.copy()
    # A disposable HOME would hide dependencies installed with pip --user.
    # Keep only an already active package directory in development builds.
    if site.ENABLE_USER_SITE and not app_tools_candidates('tesseract'):
        packages = site.getusersitepackages()
        if packages in sys.path:
            env['PYTHONPATH'] = os.pathsep.join(filter(None, (env.get('PYTHONPATH'), packages)))
    for key in ('HOME', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA', 'XDG_CONFIG_HOME',
                'XDG_CACHE_HOME', 'XDG_DATA_HOME', 'TEMP', 'TMP', 'TMPDIR'):
        env[key] = str(folder)
    env.update(QT_QPA_PLATFORM='offscreen', CMX_SESSION_BACKEND=backend,
               PYTHONDONTWRITEBYTECODE='1')
    command = [sys.executable, '-B', '-m', 'reader_comix.selftest', kind, str(folder)]
    result = subprocess.run(command, cwd=ROOT, env=env, timeout=timeout,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    actual = result.stdout.strip().decode('ascii', 'ignore')
    if actual not in ('python', 'rust', 'python-fallback'):
        actual = 'unknown'
    if actual != backend:
        return 'fail', 'BACKEND' if actual != 'unknown' else 'WORKER', actual
    if kind == 'ocr' and result.returncode == 3 and not app_tools_candidates('tesseract'):
        return 'skip', 'OCR_UNAVAILABLE', actual
    if result.returncode:
        return 'fail', kind.upper(), actual
    return 'pass', 'OK', actual


def run_selftest():
    installed = bool(app_tools_candidates('tesseract'))
    backend = 'rust' if installed else os.getenv('CMX_SESSION_BACKEND', 'python')
    if backend not in ('python', 'rust'):
        backend = 'invalid'
    deadline = monotonic() + TOTAL_SECONDS
    failed = False
    for kind in CHECKS:
        started = monotonic()
        status, code, actual = 'fail', 'TIMEOUT', 'unknown'
        try:
            if started < deadline:
                with TemporaryDirectory(prefix='cmx-test-') as tmp:
                    remaining = deadline - monotonic()
                    if remaining > 0:
                        status, code, actual = probe(kind, Path(tmp), backend, min(remaining, WORKER_SECONDS))
        except subprocess.TimeoutExpired:
            status, code = 'fail', 'TIMEOUT'
        except OSError:
            status, code = 'fail', 'IO'
        failed |= status == 'fail'
        row = dict(check=kind, status=status, code='CMX-SELFTEST-' + code,
                   ms=round((monotonic()-started)*1000), version=__version__,
                   requested=backend, backend=actual)
        if sys.stdout is not None:
            print(json.dumps(row), flush=True)
    if failed and sys.stderr is not None:
        print('CMX-SELFTEST-FAILED', file=sys.stderr)
    return int(failed)


if __name__ == '__main__':
    # Never write a fixture directly into a caller-supplied directory.
    # Parent removes the whole sandbox after the process exits and Windows
    # releases any remaining PDFium file handles, even after a timeout.
    work = Path(mkdtemp(dir=sys.argv[2]))
    raise SystemExit(worker(sys.argv[1], work))
