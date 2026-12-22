"""Reader.ComiX Library Home: hierarchical physical folders and cover grid.

The root shows only direct books and direct folders. Search is global.
Folder operations are delegated to storage.folders for safe on-disk moves.
"""
from collections import OrderedDict
import base64
import hashlib
import os
import re
import shutil
import sqlite3
from pathlib import Path
from PySide6.QtCore import Qt, QSettings, QSize, QTimer, QRect, QThreadPool, Slot, QAbstractListModel, QModelIndex
from PySide6.QtGui import QColor, QPainter, QPixmap, QIcon, QPen
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QListView, QMenu, QMessageBox, QPushButton, QInputDialog,
    QToolButton, QVBoxLayout, QWidget, QStyledItemDelegate, QStyle)
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from .scan import ScanIndex, scan_library
from ..runtime_log import failure
from .status import ElidedLabel, display_name, folder_name, library_label, safe_message
from ..__version__ import __version__
from ..storage.folders import FolderManager, FolderError, visible_entries
from ..formats.openers import open_document
from .cover_workers import ComicCoverTask, TrimCovers, CoverResultSignal, COMIC_EXTENSIONS
from .theme import BRAND_LOGO, brand_colors

class CoverDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(210,300)

    def paint(self,painter,option,index):
        painter.save()
        selected=bool(option.state & QStyle.StateFlag.State_Selected)
        cover=QRect(option.rect.x()+15,option.rect.y()+8,180,240)
        painter.fillRect(cover.translated(5,6),QColor(0,0,0,100))
        painter.fillRect(cover,QColor('#30302e'))
        icon=index.data(Qt.ItemDataRole.DecorationRole)
        if icon: icon.paint(painter,cover,Qt.AlignmentFlag.AlignCenter)
        if selected:
            painter.setPen(QPen(QColor('#2c7ef4'),2))
            painter.drawRoundedRect(cover.adjusted(-3,-3,3,3),5,5)
        painter.setPen(QColor(brand_colors()[1] if selected else '#f5f3e9'))
        painter.drawText(QRect(cover.x()-2,cover.bottom()+10,184,40),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
            str(index.data(Qt.ItemDataRole.DisplayRole)))
        painter.restore()


class ShelfModel(QAbstractListModel):
    """Keep paths in memory and resolve titles, badges and icons on demand."""
    def __init__(self, home):
        super().__init__(home)
        self.home = home
        self.folders = []
        self.paths = []
        self.rows = {}
        self.icons = {}

    def replace(self, folders, paths):
        self.beginResetModel()
        self.folders, self.paths = folders, paths
        self.rows = {path: i for i, path in enumerate(paths, len(folders))}
        self.icons.clear()
        self.endResetModel()

    def refresh(self, path):
        self.icons.pop(path, None)
        row = self.rows.get(path)
        if row is not None:
            index = self.index(row)
            self.dataChanged.emit(index, index, [])

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.folders) + len(self.paths) + 1

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        row = index.row()
        if not index.isValid() or not 0 <= row < self.rowCount():
            return None
        home = self.home
        roles = Qt.ItemDataRole
        if row < len(self.folders):
            folder = self.folders[row]
            if role == home.ROLE_KIND: return 'folder'
            if role == roles.UserRole: return str(folder)
            if role == roles.DisplayRole: return display_name(folder.name, 'Pasta')
            if role == roles.ToolTipRole: return 'Pasta: ' + folder_name(folder)
            if role == roles.DecorationRole:
                return home.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon)
            return None
        pos = row - len(self.folders)
        if pos == len(self.paths):
            if role == home.ROLE_KIND: return 'add'
            if role == roles.DisplayRole: return 'Adicionar título'
            if role == roles.DecorationRole: return home.placeholder('+')
            return None
        path = self.paths[pos]
        if role == home.ROLE_KIND: return 'book'
        if role == roles.UserRole: return path
        if role == roles.DisplayRole: return display_name(re.sub('_+', ' ', Path(path).stem).strip(), 'Documento')
        cover = home._covers.get(path)
        error = cover and cover['error']
        if role == roles.ToolTipRole:
            return display_name(Path(path).name) + ('\nCapa indisponível.' if error else '')
        if role == roles.UserRole + 1:
            if error: return 'Erro'
            book = home._books.get(path)
            if book and book['total']:
                return f"{min(book['page']+1, book['total'])}/{book['total']}"
            return '…'
        if role == roles.DecorationRole:
            if path in home.queue:
                home.queue.move_to_end(path, last=False)
            if not cover or error:
                return home.placeholder(Path(path).suffix[1:].upper())
            icon = self.icons.pop(path, None)
            if icon is None:
                if not Path(cover['cover']).is_file():
                    return home.placeholder(Path(path).suffix[1:].upper())
                icon = QIcon(cover['cover'])
            self.icons[path] = icon
            if len(self.icons) > 64:
                del self.icons[next(iter(self.icons))]
            return icon
        return None


class LibraryHome(QWidget):
    EXTENSIONS = {'.cbz', '.cbr', '.zip', '.rar', '.pdf', '.epub'}
    ROLE_KIND = 258  # Qt.UserRole + 2; integer also supports GUI import stubs

    def __init__(self, reader):
        super().__init__()
        self.reader = reader
        self.folder = QSettings('CMX','CMX').value('library_folder', '', str)
        self.files = []
        self.directories = []
        self.current_dir = Path(self.folder).resolve() if self.folder and Path(self.folder).is_dir() else None
        self.queue = OrderedDict()
        self._generation = 0
        self._trimmed_folder = None
        self._worker_active = False
        self._covers = {}
        self._books = {}
        self._placeholder_icons = {}
        # Serial background worker: avoid parallel decompression and rarfile setup.
        self._cover_pool = QThreadPool(self)
        self._cover_pool.setMaxThreadCount(1)
        self._cover_results = CoverResultSignal(self)
        self._cover_results.ready.connect(self._cover_completed)
        self.cache_dir = reader.library.path.parent / 'capas'
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        reader.library.db.execute('CREATE TABLE IF NOT EXISTS cover_cache (path TEXT PRIMARY KEY, stamp TEXT, cover TEXT, error TEXT)')
        reader.library.db.commit()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8,8,12,12)
        layout.setSpacing(0)
        details = QWidget()
        details.setObjectName('libraryRail')
        details.setFixedWidth(248)
        side = QVBoxLayout(details)
        side.setContentsMargins(18,12,18,20)
        logo = QLabel()
        pix = QPixmap()
        pix.loadFromData(base64.b64decode(BRAND_LOGO))
        logo.setPixmap(pix.scaled(32,32,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.setSpacing(14)
        side.addStretch()
        self.preview_heading = QLabel('PRÉ-VISUALIZAÇÃO')
        self.preview_heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addWidget(self.preview_heading)
        self.preview = QLabel('Selecione um título')
        self.preview.setFixedSize(212,282)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title = ElidedLabel('')
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setStyleSheet('font-size:18px;font-weight:700;')
        self.progress = QLabel('')
        self.progress.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress.setStyleSheet('font-size:14px;')
        self.open_button = QPushButton('Continuar leitura')
        self.open_button.clicked.connect(self.open_selected)
        from PySide6.QtWidgets import QProgressBar, QGraphicsDropShadowEffect
        shadow = QGraphicsDropShadowEffect(self.preview)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(0, 0, 0, 130))
        self.preview.setGraphicsEffect(shadow)
        self.completion = QProgressBar()
        self.completion.setObjectName('completion')
        self.completion.setFixedHeight(6)
        self.completion.setTextVisible(False)
        self.completion.hide()
        self.title.setMaximumHeight(70)
        for widget in (self.preview,self.title,self.progress,self.completion,self.open_button):
            side.addWidget(widget)
        side.addStretch()
        self.folder_label = ElidedLabel()
        self.folder_label.setMaximumHeight(40)
        side.addWidget(self.folder_label)

        right = QVBoxLayout()
        right.setContentsMargins(0,0,0,0)
        right.setSpacing(0)
        top = QWidget()
        top.setObjectName('libraryTop')
        nav = QHBoxLayout(top)
        nav.addWidget(logo)
        name = QLabel('Reader.ComiX')
        name.setStyleSheet('font-size:17px;font-weight:700;padding-right:16px')
        nav.addWidget(name)
        self.brand_name = name
        file_menu = QMenu(self)
        file_menu.addAction('Abrir arquivo…',reader.choose_file)
        file_menu.addAction('Abrir do Google Drive…',reader.open_drive)
        file_menu.addAction('Adicionar títulos…',self.import_files)
        file_menu.addSeparator()
        file_menu.addAction('Sair',reader.close)
        library_menu = QMenu(self)
        library_menu.addAction('Escolher pasta principal…',self.choose_folder)
        library_menu.addAction('Criar subpasta…',self.create_folder)
        library_menu.addAction('Renomear pasta atual…',self.rename_current_folder)
        library_menu.addAction('Excluir pasta atual (vazia)…',self.delete_current_folder)
        library_menu.addSeparator()
        library_menu.addAction('Atualizar capas e títulos',self.manual_refresh)
        view_menu = QMenu(self)
        view_menu.addMenu(reader.brand_menu)
        view_menu.addAction('Tela cheia',lambda: reader.showNormal() if reader.isFullScreen() else reader.showFullScreen())
        for title, menu in [('Arquivo',file_menu),('Bibliotecas',library_menu),('Exibir',view_menu)]:
            button=QToolButton();button.setText(title);button.setMenu(menu)
            button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            nav.addWidget(button)
        about=QToolButton();about.setText('Sobre')
        about.clicked.connect(lambda: QMessageBox.about(self,'Reader.ComiX',f'Reader Comix {__version__} · Estante\nLeitura de quadrinhos, PDF e EPUB.\nBusca, anotações, PDF adaptável e OCR local.'))
        nav.addWidget(about);nav.addStretch()
        close=QToolButton();close.setText('×');close.setToolTip('Fechar programa');close.clicked.connect(reader.close)
        nav.addWidget(close)
        right.addWidget(top)
        self.search=QLineEdit()
        self.search.setObjectName('librarySearch')
        self.search.setPlaceholderText('Buscar título na biblioteca…')
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.populate)
        searchrow=QHBoxLayout();searchrow.setContentsMargins(28,14,28,6);searchrow.addWidget(self.search)
        right.addLayout(searchrow)
        location_row = QHBoxLayout()
        location_row.setContentsMargins(28,0,28,7)
        self.up_button = QPushButton('← Voltar')
        self.up_button.clicked.connect(self.go_up)
        location_row.addWidget(self.up_button)
        self.location_label = ElidedLabel('Biblioteca')
        location_row.addWidget(self.location_label, 1)
        new_button = QPushButton('+ Nova pasta')
        new_button.clicked.connect(self.create_folder)
        location_row.addWidget(new_button)
        self.move_button = QPushButton('Mover livro…')
        self.move_button.clicked.connect(self.move_selected)
        location_row.addWidget(self.move_button)
        right.addLayout(location_row)
        self.grid = QListView()
        self.shelf = ShelfModel(self)
        self.grid.setModel(self.shelf)
        self.grid.setUniformItemSizes(True)
        self.grid.setObjectName('coverGrid')
        self.grid.setViewMode(QListView.ViewMode.IconMode)
        self.grid.setResizeMode(QListView.ResizeMode.Adjust)
        self.grid.setMovement(QListView.Movement.Static)
        self.grid.setWrapping(True)
        self.grid.setGridSize(QSize(210,300))
        self.grid.setIconSize(QSize(180,240))
        self.grid.setSpacing(8)
        self.grid.setItemDelegate(CoverDelegate(self.grid))
        self.grid.selectionModel().currentChanged.connect(self.update_details)
        self.grid.activated.connect(self.activate_item)
        self.grid.clicked.connect(lambda item:self.import_files() if item.data(self.ROLE_KIND) == 'add' else None)
        self.grid.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self.show_item_menu)
        right.addWidget(self.grid,1)
        self.note=QLabel('Escolha a pasta da biblioteca em Bibliotecas.')
        self.note.setWordWrap(True)
        self.note.setContentsMargins(28,6,12,12)
        right.addWidget(self.note)
        from PySide6.QtWidgets import QFrame
        self.shortcuts = QFrame()
        self.shortcuts.setObjectName('rail')
        rail = QVBoxLayout(self.shortcuts)
        rail.setContentsMargins(6, 12, 6, 12)
        for glyph, label, callback in (
            ('＋', 'Adicionar títulos', self.import_files),
            ('↗', 'Abrir arquivo', reader.choose_file),
            ('☁', 'Abrir do Google Drive', reader.open_drive),
            ('↻', 'Atualizar capas e títulos', self.manual_refresh),
        ):
            button = QToolButton()
            button.setText(glyph)
            button.setAccessibleName(label)
            button.setToolTip(label)
            button.setStyleSheet('font-size:20px')
            button.setFixedSize(36, 36)
            button.clicked.connect(callback)
            rail.addWidget(button)
        rail.addStretch()
        layout.addWidget(self.shortcuts)
        layout.addLayout(right,1)
        layout.addWidget(details)
        self.details = details
        self.loader = QTimer(self)
        self.loader.setSingleShot(True)
        self.loader.timeout.connect(self.load_cover)
        self.poll = QTimer(self)
        self.poll.setInterval(10000)
        self._scan_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='library')
        self._scan_future = self._scan_cancel = None
        self._scan_folder = None
        self._scan_index = ScanIndex(reader.library.path.with_suffix(".scan.sqlite3"))
        self._scan_timer = QTimer(self)
        self._scan_timer.timeout.connect(self._finish_scan)
        self.poll.timeout.connect(lambda: self.rescan() if self._scan_future is None else None)
        self.populate()

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, 'Escolha a pasta da biblioteca', self.folder)
        if folder:
            self.set_folder(folder)

    def set_folder(self, folder):
        self.folder = str(Path(folder).resolve())
        self.current_dir = Path(self.folder)
        self.search.clear()
        QSettings('CMX','CMX').setValue('library_folder', self.folder)
        self.rescan()

    def manual_refresh(self):
        if self.folder:
            prefix = str(Path(self.folder).resolve())
            # Reprocessa falhas para permitir uma nova tentativa após instalar dependências.
            with self.reader.library.db:
                for row in self.reader.library.db.execute('SELECT path FROM cover_cache WHERE error != ""').fetchall():
                    if Path(row[0]).is_relative_to(prefix):
                        self.reader.library.db.execute('DELETE FROM cover_cache WHERE path=?',(row[0],))
        self.rescan()

    def rescan(self):
        if self.reader.closed:
            return
        self.loader.stop()
        self._generation += 1
        if self._scan_future is not None:
            self._scan_cancel.set()
            self._scan_future.cancel()
            self._scan_future = None
            self._scan_timer.stop()
        self.queue = OrderedDict()
        if self._scan_folder != self.folder:
            self.files, self.directories = [], []
            self._scan_folder = self.folder
            self.populate()
        self._covers, self._books = self.reader.library.folder_metadata(self.folder)
        self.folder_label.setText(library_label(self.folder))
        if not self.folder:
            self.current_dir = None
            self.note.setText('Escolha a pasta da biblioteca.')
            return
        self._scan_cancel = Event()
        self._scan_generation = self._generation
        self._scan_future = self._scan_pool.submit(
            scan_library, self.folder, self.EXTENSIONS, self._covers,
            self.reader.library.key, self._scan_cancel, self._scan_index)
        self._scan_timer.start(10)

    def _finish_scan(self):
        future = self._scan_future
        if future is None or not future.done():
            return
        self._scan_timer.stop()
        self._scan_future = None
        if (self.reader.closed or self._scan_generation != self._generation
                or self._scan_cancel.is_set() or self.folder != self._scan_folder):
            return
        try:
            result = future.result()
        except (OSError, RuntimeError):
            self.note.setText('Falha ao ler a pasta. Verifique o acesso e tente novamente.')
            return
        if result is None:
            self.files, self.directories = [], []
            self.current_dir = None
            self.note.setText('Pasta indisponível. Reconecte o disco ou escolha outra pasta.')
            self.populate()
            return
        root_dir, self.files, self.directories, self.queue, failures = result
        if (self.current_dir is None or not self.current_dir.is_relative_to(root_dir)
                or not self.current_dir.is_dir()):
            self.current_dir = root_dir
        if not failures and self._trimmed_folder != root_dir:
            self._trimmed_folder = root_dir
            self._trim_cache()
        self.note.setText(f'{len(self.files)} títulos · {len(self.directories)} pastas · A Home mostra somente itens da pasta atual.' +
                          (' Algumas pastas não puderam ser lidas.' if failures else ''))
        self.populate()
        if self.queue:
            self.loader.start(30)

    def stop_scans(self):
        self.poll.stop()
        self.loader.stop()
        self._scan_timer.stop()
        if self._scan_cancel is not None:
            self._scan_cancel.set()
        self._scan_future = None
        self._scan_pool.shutdown(wait=False, cancel_futures=True)

    def _trim_cache(self):
        try:
            mib = max(1, int(os.getenv('CMX_COVER_CACHE_MIB', '256')))
        except ValueError:
            mib = 256
        records = list(self.reader.library.db.execute(
            "SELECT path,cover FROM cover_cache WHERE error = ''"))
        if records:
            self._cover_pool.start(TrimCovers(self.cache_dir, records, set(self.files), mib * 1024**2))

    def placeholder(self, label):
        icon = self._placeholder_icons.get(label)
        if icon is not None:
            return icon
        pix = QPixmap(145,174)
        pix.fill(QColor('#30302e'))
        painter = QPainter(pix)
        painter.setPen(QColor('#ffdf4d'))
        if label == '+':
            font = painter.font()
            font.setPointSize(46)
            painter.setFont(font)
        painter.drawText(pix.rect().adjusted(8,8,-8,-8), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, label)
        painter.end()
        icon = QIcon(pix)
        self._placeholder_icons[label] = icon
        return icon

    def populate(self):
        selected = self.grid.currentIndex() if hasattr(self, 'grid') else None
        selected_path = selected.data(Qt.ItemDataRole.UserRole) if selected else None
        selected_kind = selected.data(self.ROLE_KIND) if selected else None
        root_dir = Path(self.folder).resolve() if self.folder and Path(self.folder).is_dir() else None
        current = self.current_dir if self.current_dir and self.current_dir.is_dir() else root_dir
        query = self.search.text().strip().casefold()
        if root_dir:
            self.up_button.setEnabled(not query and current != root_dir)
            location = 'Biblioteca' if current == root_dir else 'Biblioteca / ' + folder_name(current)
            self.location_label.setText('Resultados em toda a biblioteca' if query else location)
        else:
            self.up_button.setEnabled(False)
            self.location_label.setText('Selecione a biblioteca principal')

        dirs, paths = visible_entries(root_dir, current, self.directories, self.files, query) if root_dir else ([], [])
        self.shelf.replace(dirs, paths)
        row = self.shelf.rows.get(selected_path)
        if selected_kind == 'folder':
            row = next((i for i, d in enumerate(dirs) if str(d) == selected_path), None)
        if row is not None or dirs or paths:
            self.grid.setCurrentIndex(self.shelf.index(row if row is not None else 0))
        self.update_details()

    def _persist_cover(self, path, stamp, cover_path, error, page_count=0):
        """All SQLite and widget updates happen on the GUI thread."""
        error = safe_message(error, 'Não foi possível gerar a capa.') if error else ''
        if error and ('CMX-RENDER-001' in error or 'CMX-STORAGE-001' in error):
            self.note.setText(error)
        previous = self._covers.get(path)
        try:
            with self.reader.library.db:
                self.reader.library.db.execute(
                    'INSERT OR REPLACE INTO cover_cache VALUES(?,?,?,?)',
                    (path, stamp, cover_path, error))
            self._covers[path] = {'path': path, 'stamp': stamp,
                                  'cover': cover_path, 'error': error}
            if previous and not error and previous['cover'] and previous['cover'] != cover_path:
                old = Path(previous['cover'])
                digest = hashlib.sha256(path.encode()).hexdigest()
                if old.parent == self.cache_dir and old.name in (digest+'.png', digest+'.jpg'):
                    try:
                        if not old.is_symlink():
                            old.unlink(missing_ok=True)
                    except OSError:
                        pass
            if page_count and not self.reader.library.typography(path) and \
                    self.reader.library.appearance(path)[1] == 'medium' and \
                    self.reader.library.alignment(path) == 'original':
                self.reader.library.add(path, page_count)
                self._books[path] = self.reader.library.get(path)
        except sqlite3.Error as exc:
            self.note.setText(failure('CMX-STORAGE-001', exc))
        self.shelf.refresh(path)
        if self.grid.currentIndex().data(Qt.ItemDataRole.UserRole) == path:
            self.update_details()

    @Slot(int, str, str, str, str, int)
    def _cover_completed(self, generation, path, stamp, temp_file, error, count):
        """Ignore obsolete results from rescans or library folder changes."""
        self._worker_active = False
        temp_path = Path(temp_file) if temp_file else None
        valid = (not self.reader.closed and generation == self._generation
                 and path in self.files)
        if valid:
            # Validate the on-disk file as well as the scan generation.
            try:
                state = Path(path).stat()
                valid = f'{state.st_mtime_ns}:{state.st_size}' == stamp
            except OSError:
                valid = False
        if valid:
            extension = '.jpg' if temp_path and temp_path.suffix == '.jpg' else '.png'
            cover_path = str(self.cache_dir / (hashlib.sha256(path.encode()).hexdigest()+extension))
            if temp_path and not error:
                try:
                    os.replace(temp_path, cover_path)
                except OSError as exc:
                    error = failure('CMX-STORAGE-001', exc)
            self._persist_cover(path, stamp, cover_path, error, count)
        if temp_path:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
        if valid and not self.queue:
            self._trim_cache()
        if self.queue and self.isVisible() and not self.reader.closed:
            self.loader.start(30)

    def load_cover(self):
        if self.reader.closed or not self.isVisible() or not self.queue or self._worker_active:
            return
        path, stamp = self.queue.popitem(last=False)
        if Path(path).suffix.lower() in COMIC_EXTENSIONS:
            # Unpacking and image decoding are the costliest operations for
            # a comic. QImage runs in the worker; QPixmap remains in the GUI.
            self._worker_active = True
            task = ComicCoverTask(self._generation, path, stamp, self.cache_dir,
                                  self._cover_results)
            self._cover_pool.start(task)
            return
        # PDF / EPUB currently retain their existing Qt rendering on the GUI
        # thread; moving QPdfDocument/QTextDocument requires a separate review.
        book = None
        cover_path = str(self.cache_dir / (hashlib.sha256(path.encode()).hexdigest()+'.png'))
        error = ''
        pages = 0
        try:
            book = open_document(path)
            pages = len(book.pages)
            pix = book.pixmap(0).scaled(300,400,Qt.AspectRatioMode.KeepAspectRatio,
                                        Qt.TransformationMode.SmoothTransformation)
            if not pix.save(cover_path,'PNG'):
                raise OSError('Não foi possível salvar a miniatura.')
        except Exception as exc:
            error = failure('CMX-RENDER-001', exc)
        finally:
            if book is not None:
                try:
                    book.close()
                except Exception as exc:
                    error = failure('CMX-RENDER-001', exc)
        self._persist_cover(path, stamp, cover_path, error, pages)
        if self.queue:
            self.loader.start(30)
        else:
            self._trim_cache()

    def update_details(self, *args):
        item = self.grid.currentIndex()
        kind = item.data(self.ROLE_KIND) if item else None
        self.open_button.setEnabled(kind in ('folder', 'book'))
        self.open_button.setText('Abrir pasta' if kind == 'folder' else 'Continuar leitura')
        self.completion.hide()
        self.move_button.setEnabled(kind == 'book')
        if kind not in ('folder', 'book'):
            self.preview.clear()
            self.preview.setText('Selecione um título ou uma pasta')
            self.title.clear()
            self.title.setToolTip('')
            self.progress.clear()
            return
        path = item.data(Qt.ItemDataRole.UserRole)
        self.preview.setPixmap(item.data(Qt.ItemDataRole.DecorationRole).pixmap(212,282))
        if args and item is not args[-1]:
            from PySide6.QtCore import QPropertyAnimation
            effect = self.preview.graphicsEffect()
            self.preview_animation = QPropertyAnimation(effect, b'blurRadius', self)
            self.preview_animation.setDuration(180)
            self.preview_animation.setStartValue(7.0)
            self.preview_animation.setEndValue(20.0)
            self.preview_animation.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        self.title.setText(item.data(Qt.ItemDataRole.DisplayRole))
        self.title.setToolTip(item.data(Qt.ItemDataRole.ToolTipRole))
        if kind == 'folder':
            parent = os.path.normcase(path)
            count = sum(os.path.normcase(os.path.dirname(p)) == parent for p in self.files)
            self.progress.setText(f'{count} títulos nesta pasta')
        else:
            badge = str(item.data(Qt.ItemDataRole.UserRole + 1))
            self.progress.setText(f'{Path(path).suffix[1:].upper()}  ·  Página {badge}')
            if '/' in badge:
                page, total = map(int, badge.split('/'))
                if total > 0:
                    self.completion.setValue(round(100 * page / total))
                    self.completion.show()

    def minimumSizeHint(self):
        # Reserve space for the compact layout independently of the visible preview.
        return QSize(640, 420)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.shortcuts.setVisible(self.width() >= 1080)
        self.brand_name.setVisible(self.width() >= 850)
        self.details.setVisible(self.width() >= 960 and self.height() >= 560)
        self.folder_label.setVisible(self.height() >= 650)
        self.preview_heading.setVisible(self.height() >= 690)


    def activate_item(self, item):
        if item is None or not item.isValid():
            return
        kind = item.data(self.ROLE_KIND)
        path = item.data(Qt.ItemDataRole.UserRole)
        if kind == 'folder':
            self.open_folder(path)
        elif kind == 'book' and path:
            self.reader.open_book(path)
        elif kind == 'add':
            self.import_files()

    def open_selected(self):
        self.activate_item(self.grid.currentIndex())

    def open_folder(self, path):
        if not self.folder:
            return
        directory = Path(path).resolve()
        root_dir = Path(self.folder).resolve()
        if directory.is_dir() and directory.is_relative_to(root_dir) and not directory.is_symlink():
            self.current_dir = directory
            self.search.clear()
            self.populate()

    def go_up(self):
        if not self.folder:
            return
        root_dir = Path(self.folder).resolve()
        if self.current_dir and self.current_dir != root_dir:
            self.current_dir = self.current_dir.parent
            self.search.clear()
            self.populate()

    def _manager(self):
        if not self.folder or not Path(self.folder).is_dir():
            raise FolderError('Selecione primeiro a pasta principal da biblioteca.')
        return FolderManager(self.reader.library, self.folder)

    def _operation(self, action):
        self.loader.stop()
        self._generation += 1  # invalidate results from workers running for old paths
        try:
            result = action(self._manager())
        except (OSError, ValueError, sqlite3.Error, RuntimeError) as error:
            QMessageBox.warning(self, 'Não foi possível organizar a biblioteca',
                safe_message(error, 'Verifique as permissões e tente novamente.'))
            self.rescan()
            return None
        self.rescan()
        self.reader.refresh_library()
        return result

    def create_folder(self):
        name, ok = QInputDialog.getText(self, 'Nova pasta', 'Nome da nova pasta:')
        if not ok:
            return
        parent = self.current_dir or self.folder
        self._operation(lambda mgr: mgr.create(parent, name))

    def rename_folder(self, folder):
        old = Path(folder)
        name, ok = QInputDialog.getText(self, 'Renomear pasta', 'Novo nome:', text=folder_name(folder))
        if not ok:
            return
        current = self.current_dir
        new = self._operation(lambda mgr: mgr.rename(old, name))
        if new and current and current.is_relative_to(old):
            self.current_dir = new / current.relative_to(old)
            self.populate()

    def rename_current_folder(self):
        if not self.folder or not self.current_dir or self.current_dir == Path(self.folder).resolve():
            QMessageBox.information(self, 'Renomear pasta', 'Abra uma subpasta para renomeá-la.')
            return
        self.rename_folder(self.current_dir)

    def delete_folder(self, folder):
        name = folder_name(folder)
        if QMessageBox.question(self, 'Excluir pasta vazia',
                f'Excluir a pasta vazia "{name}"?\nArquivos nunca serão excluídos por esta operação.') != QMessageBox.StandardButton.Yes:
            return
        was_current = self.current_dir == Path(folder)
        if self._operation(lambda mgr: mgr.delete_empty(folder)) is not None and was_current:
            self.current_dir = Path(folder).parent
            self.populate()

    def delete_current_folder(self):
        if not self.folder or not self.current_dir or self.current_dir == Path(self.folder).resolve():
            QMessageBox.information(self, 'Excluir pasta', 'Abra uma subpasta vazia para excluí-la.')
            return
        self.delete_folder(self.current_dir)

    def move_selected(self):
        item = self.grid.currentIndex()
        if item and item.data(self.ROLE_KIND) == 'book':
            self.move_book(item.data(Qt.ItemDataRole.UserRole))

    def move_book(self, source):
        if not self.folder:
            return
        try:
            manager = self._manager()
            targets = [manager.root] + manager.folders()
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'Biblioteca indisponível',
                safe_message(exc, 'Verifique o acesso à pasta e tente novamente.'))
            return
        names = ['Biblioteca (raiz)'] + [
            ' / '.join(display_name(part, 'Pasta') for part in x.relative_to(manager.root).parts)
            for x in targets[1:]]
        selected = next((i for i, p in enumerate(targets) if p == Path(source).parent), 0)
        choice, ok = QInputDialog.getItem(self, 'Mover livro',
            'Escolha a pasta de destino:', names, selected, False)
        if not ok:
            return
        destination = targets[names.index(choice)]
        self._operation(lambda mgr: mgr.move_book(source, destination))

    def show_item_menu(self, point):
        item = self.grid.indexAt(point)
        menu = QMenu(self)
        if item is None or not item.isValid():
            menu.addAction('Criar pasta…', self.create_folder)
        else:
            kind = item.data(self.ROLE_KIND)
            path = item.data(Qt.ItemDataRole.UserRole)
            if kind == 'folder':
                menu.addAction('Abrir pasta', lambda: self.open_folder(path))
                menu.addAction('Renomear pasta…', lambda: self.rename_folder(path))
                menu.addAction('Excluir pasta vazia…', lambda: self.delete_folder(path))
            elif kind == 'book':
                menu.addAction('Abrir livro', lambda: self.reader.open_book(path))
                menu.addAction('Mover para pasta…', lambda: self.move_book(path))
            else:
                menu.addAction('Adicionar títulos…', self.import_files)
        menu.exec(self.grid.viewport().mapToGlobal(point))

    def import_files(self):
        if not self.folder or not Path(self.folder).is_dir():
            self.choose_folder()
        if not self.folder or not Path(self.folder).is_dir():
            return
        files,_ = QFileDialog.getOpenFileNames(self, 'Adicionar títulos à pasta atual', '',
            'Leituras (*.cbz *.cbr *.zip *.rar *.pdf *.epub)')
        errors = []
        for source in files:
            source = Path(source)
            if source.resolve().is_relative_to(Path(self.folder).resolve()):
                continue
            target = (self.current_dir or Path(self.folder))/source.name
            number = 2
            while target.exists():
                target = (self.current_dir or Path(self.folder))/f'{source.stem} ({number}){source.suffix}'
                number += 1
            created = False
            try:
                with source.open('rb') as src, target.open('xb') as dst:
                    created = True
                    shutil.copyfileobj(src,dst)
            except OSError as exc:
                if created:
                    try:
                        target.unlink()
                    except OSError:
                        pass
                errors.append(f'{display_name(source.name, "Arquivo")}: '
                              f'{safe_message(exc, "não foi possível copiar.")}')
        self.rescan()
        if errors:
            QMessageBox.warning(self,'Falha ao adicionar','\n'.join(errors))
