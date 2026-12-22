"""Background cover decoding for comic archives (CBZ/CBR/ZIP/RAR).

A QPixmap MUST stay on the GUI thread. The worker only creates QImage,
which Qt permits in non-GUI threads. Database and widget operations remain
in LibraryHome. Each cover writes to a unique temporary image that the GUI
commits only after checking the current scan generation.
"""
import hashlib
from pathlib import Path
from ..runtime_log import failure
from uuid import uuid4
from PySide6.QtCore import QObject, QRunnable, Signal, Qt
from PySide6.QtGui import QImage
from ..formats.comic import ComicArchive


COMIC_EXTENSIONS = {'.cbz', '.cbr', '.zip', '.rar'}


def cover_image(data):
    """Use a smaller JPEG decode when the source is large enough."""
    if data.startswith(b'\xff\xd8'):
        from PySide6.QtCore import QBuffer, QIODevice
        from PySide6.QtGui import QImageReader
        device = QBuffer()
        device.setData(data)
        device.open(QIODevice.OpenModeFlag.ReadOnly)
        reader = QImageReader(device, b'jpeg')
        size = reader.size()
        if not size.isEmpty() and (size.width() > 1200 or size.height() > 1600):
            reader.setScaledSize(size.scaled(600, 800, Qt.AspectRatioMode.KeepAspectRatio))
            preview = reader.read()
            if not preview.isNull():
                return preview
    return QImage.fromData(data)


class CoverResultSignal(QObject):
    ready = Signal(int, str, str, str, str, int)


class ComicCoverTask(QRunnable):
    def __init__(self, generation, path, stamp, cache_dir, result_signal):
        super().__init__()
        self.generation = generation
        self.path = str(path)
        self.stamp = stamp
        self.cache_dir = Path(cache_dir)
        self.result_signal = result_signal

    def run(self):
        book = None
        error = ''
        pages = 0
        temp_path = self.cache_dir / (hashlib.sha256(self.path.encode('utf-8')).hexdigest()
                                      + '.' + uuid4().hex + '.tmp.png')
        try:
            book = ComicArchive(self.path)
            pages = len(book.pages)
            data = book.read_page_bytes(0)
            image = cover_image(data)
            if image.isNull():
                raise ValueError('Não foi possível decodificar a imagem de capa.')
            thumb = image.scaled(300, 400, Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
            if data.startswith(b'\xff\xd8') and not thumb.hasAlphaChannel():
                jpeg = temp_path.with_suffix('.jpg')
                if thumb.save(str(jpeg), 'JPEG', 96):
                    temp_path = jpeg
                else:
                    jpeg.unlink(missing_ok=True)
            if temp_path.suffix == '.png' and not thumb.save(str(temp_path), 'PNG'):
                raise OSError('Não foi possível salvar a miniatura.')
        except Exception as exc:
            error = failure('CMX-RENDER-001', exc)
        finally:
            if book is not None:
                try:
                    book.close()
                except Exception as exc:
                    # Never strand the UI queue if archive cleanup raises.
                    if not error:
                        error = failure('CMX-RENDER-001', exc)
        if error:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
        self.result_signal.ready.emit(self.generation, self.path, self.stamp,
                                      str(temp_path) if not error else '', error, pages)


class TrimCovers(QRunnable):
    """Soft budget. Only evict registered thumbnails outside the active scan."""
    def __init__(self, directory, records, active, budget):
        super().__init__()
        self.directory, self.records = directory, records
        self.active, self.budget = active, budget

    def run(self):
        total = 0
        candidates = []
        for source, filename in self.records:
            if not filename:
                continue
            digest = hashlib.sha256(source.encode()).hexdigest()
            path = Path(filename)
            if path.parent != self.directory or path.name not in (digest+'.png', digest+'.jpg'):
                continue
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                stat = path.stat()
                total += stat.st_size
                if source not in self.active:
                    candidates.append((stat.st_mtime_ns, path, stat.st_size))
            except OSError:
                continue
        for stamp, path, size in sorted(candidates):
            if total <= self.budget:
                break
            try:
                if not path.is_symlink() and path.stat().st_mtime_ns == stamp:
                    path.unlink()
                    total -= size
            except OSError:
                continue
