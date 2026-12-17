"""CBZ/CBR archive access. Only the requested page is decoded."""

import os
import re
import shutil
from pathlib import Path
from zipfile import ZipFile, is_zipfile
from .bundled_tools import app_tools_candidates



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
    MAX_PAGE_BYTES = 64 * 1024 * 1024

    def __init__(self, path):
        self._local = isinstance(path, (str, os.PathLike))
        self._pool = self._pending = None
        self.is_rar = False
        self.archive = None
        if is_zipfile(path):
            self.archive = ZipFile(path)
        else:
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
                raise ValueError(f"Não foi possível abrir o CBR/RAR. Confira se está completo e sem senha.\n{error}") from error
        self.pages = sorted(
            [entry for entry in self.archive.infolist()
             if not entry.is_dir()
             and Path(entry.filename).suffix.lower() in self.EXTENSIONS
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
        if self._pending and self._pending[0] == index:
            _, future = self._pending
            self._pending = None
            if not future.cancel():
                try:
                    return future.result()
                except Exception:
                    pass  # Retry speculative failures through the normal reader.
        return self._read_entry(index), None

    def prefetch_display(self, index):
        if (0 <= index < len(self.pages)
                and self.pages[index].filename.lower().endswith(('.jpg', '.jpeg'))):
            self.prefetch(index, decode=True)
        else:
            self.prefetch(-1)  # Release any completed speculative result.

    def _prepare(self, index, decode):
        data = self._read_entry(index)
        if decode and data.startswith(b'\xff\xd8'):
            from PySide6.QtCore import QBuffer, QIODevice
            from PySide6.QtGui import QImageReader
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
            self._pending = index, self._pool.submit(self._prepare, index, decode)
        except RuntimeError:
            pass  # Thread unavailable. Navigation still works synchronously.

    def _read_entry(self, index):
        entry = self.pages[index]
        if entry.file_size > self.MAX_PAGE_BYTES:
            raise ValueError("Esta imagem excede o limite de 64 MB por página.")
        if (entry.needs_password() if self.is_rar else entry.flag_bits & 1):
            raise ValueError("Esta versão não abre páginas protegidas por senha.")
        with self.archive.open(entry) as stream:
            data = stream.read(self.MAX_PAGE_BYTES + 1)
        if len(data) > self.MAX_PAGE_BYTES:
            raise ValueError("Esta imagem excede o limite de tamanho permitido.")
        return data

    def fitted_page(self, index, viewport):
        """Page-fit JPEG preview and original geometry. Never used for export."""
        from PySide6.QtCore import QBuffer, QIODevice, QSize
        from PySide6.QtGui import QImageReader, QPixmap
        data, image = self._page(index)
        if image is None and data.startswith(b'\xff\xd8'):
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
        if not result.loadFromData(data):
            raise ValueError("Não foi possível decodificar a imagem desta página.")
        return result

    def close(self):
        self._local = False
        if self._pool:
            self._pool.shutdown(wait=True, cancel_futures=True)
            self._pool = self._pending = None
        self.archive.close()
