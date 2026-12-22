"""CBZ/CBR archive access. Only the requested page is decoded."""

import os
import re
import shutil
from threading import RLock
from pathlib import Path
from zipfile import BadZipFile, ZipFile
from .bundled_tools import app_tools_candidates



# Avoid competing Qt JPEG decoders in the GUI and prefetch worker.
# Do not hold this lock while waiting for futures or reading the archive.
_decode_lock = RLock()


def natural_key(name):
    """Ordena pagina2 antes de pagina10, inclusive em subpastas."""
    return [(1, int(part)) if part.isdigit() else (0, part.casefold())
            for part in re.split(r"(\d+)", name)]


def configure_rar_backend():
    """Localiza o extrator, inclusive no local padrão do Windows sem PATH."""
    from PySide6.QtCore import QSettings
    try:
        import rarfile
    except ImportError as error:
        raise ValueError(
            "Para abrir CBR/RAR, instale rarfile no ambiente do CMX:\n\n"
            ".\\.venv\\Scripts\\python.exe -m pip install rarfile==4.5\n\n"
            "Instale também o 7-Zip. A leitura de CBZ continua disponível.") from error
    configured = QSettings('CMX', 'CMX').value('sevenzip_path', '', str)
    candidates = [configured, *(str(p) for p in app_tools_candidates('sevenzip')),
                  shutil.which('7z'), shutil.which('7zz')]
    for variable in ('ProgramW6432', 'ProgramFiles', 'ProgramFiles(x86)'):
        root = os.environ.get(variable)
        if root:
            candidates.append(str(Path(root) / '7-Zip' / '7z.exe'))
    if os.name == 'nt':
        candidates.extend([r'C:\Program Files\7-Zip\7z.exe', r'C:\Program Files (x86)\7-Zip\7z.exe'])
    executable = next((str(Path(path)) for path in candidates if path and Path(path).is_file()), None)
    if executable:
        rarfile.SEVENZIP_TOOL = executable
    try:
        rarfile.tool_setup(unrar=False, unar=False, bsdtar=False,
                           sevenzip=bool(executable), sevenzip2=False, force=True)
    except (rarfile.RarCannotExec, TypeError) as error:
        raise ValueError(
            "O CMX não encontrou um 7-Zip compatível.\n"
            "Instale o 7-Zip pelo site oficial e tente novamente.\n"
            "Se já instalou, use Ferramentas → Localizar 7-Zip e selecione 7z.exe.\n"
            "Atualize também a biblioteca rarfile para a versão 4.5.") from error
    return rarfile


class ComicArchive:
    EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
    RECENT_BYTES = 2 * 1024 * 1024
    RECENT_PAGES = 3
    MAX_PAGE_BYTES = 64 * 1024 * 1024

    def __init__(self, path):
        self._local = isinstance(path, (str, os.PathLike))
        self._pool = self._pending = None
        self.is_rar = False
        self.archive = None
        self._recent = {}
        try:
            self.archive = ZipFile(path)
        except BadZipFile:
            if hasattr(path, 'read') and hasattr(path, 'seek'):
                raise ValueError('O quadrinho remoto não contém um ZIP/CBZ válido. Baixe uma cópia offline.')
            with open(path, 'rb') as stream:
                signature = stream.read(8)
            if not signature.startswith(b'Rar!\x1a\x07'):
                raise ValueError("O arquivo não é um ZIP/CBZ ou RAR/CBR válido.")
            rarfile = configure_rar_backend()
            try:
                self.archive = rarfile.RarFile(path, errors='strict')
                if self.archive.needs_password():
                    raise ValueError("Esta versão ainda não abre CBR/RAR protegidos por senha.")
                if len(self.archive.volumelist()) > 1:
                    raise ValueError("Esta versão ainda não abre RAR dividido em vários volumes.")
                self.is_rar = True
            except Exception as error:
                if self.archive:
                    self.archive.close()
                if isinstance(error, ValueError):
                    raise
                raise ValueError("Não foi possível abrir o CBR/RAR. Confira se está completo e sem senha.") from error
        extensions = {ext[1:] for ext in self.EXTENSIONS}
        self.pages = sorted(
            [entry for entry in self.archive.infolist()
             if not entry.is_dir()
             and entry.filename.rpartition(".")[2].lower() in extensions
             and not any(part.startswith((".", "__MACOSX"))
                         for part in entry.filename.replace("\\", "/").split("/"))],
            key=lambda entry: natural_key(entry.filename),
        )
        if not self.pages:
            self.close()
            raise ValueError("O arquivo não contém imagens JPG, PNG, WEBP ou BMP.")

    def read_page_bytes(self, index):
        """Reads image bytes without creating a GUI-only QPixmap.

        The comic cover worker can safely decode the bytes with QImage in
        another thread; regular reading continues using pixmap().
        """
        return self._page(index)[0]

    def _page(self, index):
        if not self._local:
            return self._read_entry(index), None
        # Only the consumer updates this per-document LRU. Workers receive
        # immutable bytes, never references to the mutable cache.
        data = self._recent.pop(index, None)
        image = None
        if self._pending and self._pending[0] == index:
            _, future = self._pending
            self._pending = None
            if not future.cancel():
                try:
                    data, image = future.result()
                except Exception:
                    pass  # Retry speculative failures through the normal reader.
        if data is None:
            data = self._read_entry(index)
        if len(data) <= self.RECENT_BYTES:
            self._recent[index] = data
            while (len(self._recent) > self.RECENT_PAGES or
                   sum(map(len, self._recent.values())) > self.RECENT_BYTES):
                del self._recent[next(iter(self._recent))]
        return data, image

    def prefetch_display(self, index):
        if (0 <= index < len(self.pages)
                and self.pages[index].filename.lower().endswith(('.jpg', '.jpeg'))):
            self.prefetch(index, decode=True)
        else:
            self.prefetch(-1)  # Release any completed speculative result.

    def _prepare(self, index, decode, data):
        if data is None:
            data = self._read_entry(index)
        if decode and data.startswith(b'\xff\xd8'):
            from PySide6.QtCore import QBuffer, QIODevice
            from PySide6.QtGui import QImageReader
            with _decode_lock:
                buffer = QBuffer()
                buffer.setData(data)
                buffer.open(QIODevice.OpenModeFlag.ReadOnly)
                reader = QImageReader(buffer, b'jpeg')
                size = reader.size()
                # Bound speculative JPEG raster to ~24 MiB at 32 bits/pixel.
                if not size.isEmpty() and size.width() * size.height() <= 6_000_000:
                    image = reader.read()
                    if not image.isNull():
                        return data, image
        return data, None

    def prefetch(self, index, *, decode=False):
        """GUI-owned scheduler. At most one outstanding local ZIP read."""
        if not self._local or self.is_rar:
            return
        if self._pending:
            previous, future = self._pending
            if previous == index:
                return
            if not future.done() and not future.cancel():
                return  # Busy with an old request. Never queue more work.
            self._pending = None
        if not 0 <= index < len(self.pages):
            return
        entry = self.pages[index]
        if entry.file_size > 8 * 1024 * 1024 or entry.flag_bits & 1:
            return
        try:
            if self._pool is None:
                from concurrent.futures import ThreadPoolExecutor
                self._pool = ThreadPoolExecutor(max_workers=1)
            self._pending = index, self._pool.submit(self._prepare, index, decode, self._recent.get(index))
        except RuntimeError:
            pass  # Thread unavailable. Navigation still works synchronously.

    def _read_entry(self, index):
        entry = self.pages[index]
        if not 0 <= entry.file_size <= self.MAX_PAGE_BYTES:
            raise ValueError("Esta imagem excede o limite de 64 MB por página.")
        if (entry.needs_password() if self.is_rar else entry.flag_bits & 1):
            raise ValueError("Esta versão não abre páginas protegidas por senha.")
        with self.archive.open(entry) as stream:
            data = stream.read(entry.file_size + 1)
        if len(data) != entry.file_size:
            raise ValueError("Tamanho da página diferente do informado no arquivo.")
        return data

    def fitted_page(self, index, viewport):
        """Page-fit JPEG preview and original geometry. Never used for export."""
        from PySide6.QtCore import QBuffer, QIODevice, QSize
        from PySide6.QtGui import QImageReader, QPixmap
        data, image = self._page(index)
        if image is None and data.startswith(b'\xff\xd8'):
            with _decode_lock:
                buffer = QBuffer()
                buffer.setData(data)
                buffer.open(QIODevice.OpenModeFlag.ReadOnly)
                reader = QImageReader(buffer, b'jpeg')
                size = reader.size()
                w, h = size.width(), size.height()
                if not size.isEmpty() and 8_000_000 < w*h <= 32_000_000:
                    if min(viewport.width()/w, viewport.height()/h) <= 0.5:
                        reader.setScaledSize(QSize((w+1)//2, (h+1)//2))
                        preview = reader.read()
                        if not preview.isNull():
                            return QPixmap.fromImage(preview), (w, h)
        pix = self._pixmap(data, image)
        return pix, (pix.width(), pix.height())

    def pixmap(self, index):
        return self._pixmap(*self._page(index))

    @staticmethod
    def _pixmap(data, image):
        from PySide6.QtGui import QPixmap
        if image is not None:
            return QPixmap.fromImage(image)
        result = QPixmap()
        with _decode_lock:
            if not result.loadFromData(data):
                raise ValueError("Não foi possível decodificar a imagem desta página.")
        return result

    def close(self):
        self._local = False
        self._recent.clear()
        if self._pool:
            self._pool.shutdown(wait=True, cancel_futures=True)
            self._pool = self._pending = None
        self.archive.close()
