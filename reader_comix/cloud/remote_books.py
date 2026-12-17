"""Qt-backed readers for bounded cloud ranges (imported only on user request)."""
from __future__ import annotations

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import threading

from PySide6.QtCore import QIODevice
from PySide6.QtPdf import QPdfDocument

from ..formats.comic import ComicArchive
from ..formats.pdf import PdfBook
from .ranges import RangeReader


class RangeQtDevice(QIODevice):
    """Seekable Qt device that feeds PDFium from a bounded remote byte stream.

    Network access can take time, particularly at initial PDF opening. This
    early streaming mode is intentionally opt-in; the user can download an
    offline copy for a predictable experience or unsupported PDF features.
    """

    def __init__(self, reader: RangeReader, parent=None):
        super().__init__(parent)
        self.reader = reader
        if not self.open(QIODevice.OpenModeFlag.ReadOnly):
            raise IOError('Não foi possível abrir o dispositivo de leitura remota.')

    def isSequential(self):
        return False

    def size(self):
        return self.reader.size_bytes

    def pos(self):
        return self.reader.tell()

    def seek(self, pos):
        if pos < 0:
            return False
        # Synchronize QIODevice's internal buffered position with the source.
        if not super().seek(pos):
            return False
        self.reader.seek(pos)
        return True

    def readData(self, maxlen):
        if maxlen <= 0:
            return b''
        return self.reader.read(maxlen)

    def writeData(self, _data):
        return -1  # strictly read-only

    def close(self):
        super().close()
        self.reader.close()


class RemotePdfBook(PdfBook):
    """QPdfDocument reads only the ranges requested by the PDF engine."""
    def __init__(self, range_reader: RangeReader):
        self.remote_reader = range_reader
        self.remote_device = None
        self.document = None
        try:
            self.remote_device = RangeQtDevice(range_reader)
            self.document = QPdfDocument(None)
            # QPdfDocument.load(QIODevice) returns *None* in Qt/PySide6.
            # The filename overload returns an Error enum; checking that
            # return value here caused "NoneType has no attribute name".
            self.document.load(self.remote_device)
            if self.document.status() == QPdfDocument.Status.Loading:
                # Some Qt builds finish parsing the device asynchronously.
                # Process Qt events with an upper bound rather than declaring
                # a valid document invalid while its status is still Loading.
                from PySide6.QtCore import QEventLoop, QTimer
                loop = QEventLoop()
                self.document.statusChanged.connect(
                    lambda status: loop.quit() if status != QPdfDocument.Status.Loading else None)
                QTimer.singleShot(10000, loop.quit)
                if self.document.status() == QPdfDocument.Status.Loading:
                    loop.exec()
            if self.document.status() != QPdfDocument.Status.Ready:
                error = self.document.error()
                name = getattr(error, 'name', None) or str(error)
                raise ValueError('O PDF não pôde ser aberto por intervalos. '
                                 'Use Baixar para leitura offline. '
                                 f'Estado: {self.document.status()}; erro: {name}')
            count = self.document.pageCount()
            if count < 1:
                raise ValueError('O arquivo remoto não contém páginas PDF legíveis.')
            self.pages = range(count)
            self.native_document = self.document
            self.ocr_records = {}
            self.ocr_pages = {}
        except Exception:
            self.close()
            raise

    def close(self):
        if self.document is not None:
            self.document.close()
        if self.remote_device is not None:
            self.remote_device.close()
        else:
            self.remote_reader.close()


class RemotePagePending(IOError):
    """Page request scheduled off the GUI thread, not a user-facing failure."""


class RemoteComicArchive(ComicArchive):
    """Remote CBZ with nonblocking page navigation and bounded decoded-page data.

    ZIP directory reading occurs on initial opening; page-by-page decompression
    and all HTTP Range requests happen on a single worker, never from Qt paint
    or Reader.load_display(). The GUI only turns *ready* bytes into QPixmap.
    """
    PAGE_CACHE_LIMIT = 24 * 1024 * 1024
    MAX_QUEUED = 3

    def __init__(self, range_reader: RangeReader):
        self.remote_reader = range_reader
        self._closed = False
        self._task_lock = threading.RLock()
        self._remote_pending = {}
        self._ready = OrderedDict()
        self._ready_bytes = 0
        self._executor = None
        try:
            super().__init__(range_reader)
            self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='cmx-remote-page')
        except Exception:
            range_reader.close()
            raise

    def request_page(self, index: int, *, ahead: bool = False) -> None:
        """Return immediately, with an upper bound on pending network requests."""
        if not 0 <= index < len(self.pages):
            raise IndexError(index)
        with self._task_lock:
            if self._closed or index in self._ready or index in self._remote_pending:
                return
            if len(self._remote_pending) >= self.MAX_QUEUED:
                if ahead:
                    return
                # Old completed tasks must not block newer navigation requests.
                # Their data can be fetched again if visited later.
                for old_index, task in list(self._remote_pending.items()):
                    if task.done() or task.cancel():
                        del self._remote_pending[old_index]
                        break
                if len(self._remote_pending) >= self.MAX_QUEUED:
                    return
            self._remote_pending[index] = self._executor.submit(ComicArchive.read_page_bytes, self, index)

    def prefetch(self, index: int) -> None:
        self.request_page(index)
        if index + 1 < len(self.pages):
            self.request_page(index + 1, ahead=True)

    def page_ready(self, index: int) -> bool:
        """An O(1) nonblocking probe safe from Qt timers."""
        with self._task_lock:
            return index in self._ready or (index in self._remote_pending and self._remote_pending[index].done())

    def _ready_data(self, index: int) -> bytes:
        self.prefetch(index)
        with self._task_lock:
            cached = self._ready.get(index)
            if cached is not None:
                self._ready.move_to_end(index)
                return cached
            task = self._remote_pending.get(index)
            if task is None or not task.done():
                raise RemotePagePending(f'Carregando página {index + 1} da nuvem…')
            del self._remote_pending[index]
        # .result() cannot block because task.done() was checked above.
        data = task.result()
        with self._task_lock:
            if self._closed:
                raise OSError('Livro remoto encerrado.')
            self._ready[index] = data
            self._ready_bytes += len(data)
            while self._ready_bytes > self.PAGE_CACHE_LIMIT and len(self._ready) > 1:
                _, evicted = self._ready.popitem(last=False)
                self._ready_bytes -= len(evicted)
        self.prefetch(index)
        return data

    def pixmap(self, index):
        from PySide6.QtGui import QPixmap
        data = self._ready_data(index)
        image = QPixmap()
        if not image.loadFromData(data):
            raise ValueError(f'Não foi possível decodificar a página {index + 1}.')
        return image

    def read_page_bytes(self, index):
        # Other consumers such as export can see pending, and should try again
        # once the page is ready instead of silently initiating network on UI.
        return self._ready_data(index)

    def close(self):
        with self._task_lock:
            self._closed = True
            pool = self._executor
            self._executor = None
            self._remote_pending.clear()
            self._ready.clear()
            self._ready_bytes = 0
        if pool is not None:
            pool.shutdown(wait=False, cancel_futures=True)

        def finish_cleanup():
            # Never block the Qt event loop waiting for HTTP or ZIP I/O.
            if pool is not None:
                pool.shutdown(wait=True)
            try:
                if self.archive is not None:
                    self.archive.close()
            finally:
                self.remote_reader.close()

        threading.Thread(target=finish_cleanup, name='cmx-remote-cleanup', daemon=True).start()
