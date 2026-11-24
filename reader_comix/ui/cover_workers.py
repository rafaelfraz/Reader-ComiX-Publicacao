"""Background cover decoding for comic archives (CBZ/CBR/ZIP/RAR).

A QPixmap MUST stay on the GUI thread. The worker only creates QImage,
which Qt permits in non-GUI threads. Database and widget operations remain
in LibraryHome. Each cover writes to a unique temporary PNG that the GUI
commits only after checking the current scan generation.
"""
import hashlib
from pathlib import Path
from uuid import uuid4
from PySide6.QtCore import QObject, QRunnable, Signal, Qt
from PySide6.QtGui import QImage
from ..formats.comic import ComicArchive


COMIC_EXTENSIONS = {'.cbz', '.cbr', '.zip', '.rar'}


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
            image = QImage.fromData(book.read_page_bytes(0))
            if image.isNull():
                raise ValueError('Não foi possível decodificar a imagem de capa.')
            thumb = image.scaled(300, 400, Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
            if not thumb.save(str(temp_path), 'PNG'):
                raise OSError('Não foi possível salvar a miniatura.')
        except Exception as exc:
            error = str(exc)
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
        finally:
            if book is not None:
                try:
                    book.close()
                except Exception as exc:
                    # Never strand the UI queue if archive cleanup raises.
                    if not error:
                        error = str(exc)
        self.result_signal.ready.emit(self.generation, self.path, self.stamp,
                                      str(temp_path) if not error else '', error, pages)
