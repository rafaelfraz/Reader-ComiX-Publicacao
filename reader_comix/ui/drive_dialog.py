"""On-demand, read-only Drive browser. Google dependencies are imported by cloud.drive."""
from __future__ import annotations

from pathlib import Path
import threading

from PySide6.QtCore import Qt, QSettings, QThread, QObject, Signal, Slot
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QListWidget, QListWidgetItem, QFileDialog, QMessageBox,
    QProgressBar, QComboBox)

from ..cloud.drive import DriveSession, DriveEntry, cached_documents, DriveError, DownloadCancelled
from ..cloud.remote import REMOTE_EXTENSIONS, prepare_remote_document
from .status import ElidedLabel
from ..runtime_log import failure


class _DriveWorker(QObject):
    succeeded = Signal(str, object)
    failed = Signal(str)
    cancelled = Signal()
    progress = Signal(int)

    def __init__(self, operation, session, *, oauth_path='', folder='root', token=None,
                 item=None, cache_root=None, stop=None):
        super().__init__()
        self.operation = operation
        self.session = session
        self.oauth_path = oauth_path
        self.folder = folder
        self.token = token
        self.item = item
        self.cache_root = cache_root
        self.stop = stop or threading.Event()

    @Slot()
    def run(self):
        try:
            if self.operation == 'connect':
                self.session.connect(self.oauth_path)
                result = True
            elif self.operation == 'list':
                if not self.session.browser:
                    raise DriveError('Conecte sua conta para consultar arquivos na nuvem.')
                result = self.session.browser.list_folder(self.folder, page_token=self.token)
            elif self.operation == 'remote':
                if not self.session.browser:
                    raise DriveError('Conecte sua conta para iniciar leitura remota.')
                if self.cache_root is None:
                    raise DriveError('Erro interno: pasta de referência da leitura remota não foi informada.')
                result = prepare_remote_document(
                    self.session.browser.service, self.item, self.cache_root.parent)
            elif self.operation == 'download':
                if not self.session.browser:
                    raise DriveError('Conecte sua conta antes de baixar arquivos.')
                result = self.session.browser.download(
                    self.item, self.cache_root, progress=self.progress.emit,
                    cancelled=self.stop.is_set)
            else:
                raise DriveError('Operação desconhecida.')
            self.succeeded.emit(self.operation, result)
        except DownloadCancelled:
            self.cancelled.emit()
        except Exception as error:
            message = failure('CMX-NETWORK-001', error)
            self.failed.emit(message)


class DriveDialog(QDialog):
    """Select a remote document without adding it to the physical Home library."""

    def __init__(self, reader):
        super().__init__(reader)
        self.setWindowTitle('Google Drive — Reader.ComiX 2')
        self.resize(790, 560)
        self.reader = reader
        self.session = DriveSession()
        self.settings = QSettings('CMX', 'CMX')
        self.cache_root = reader.library.path.parent / 'google_drive_cache'
        self.file_to_open: Path | None = None
        self.file_display_name: str | None = None
        self.remote_document = None
        self.folders = [('root', 'Meu Drive')]
        self._next_token = None
        self._offline = False
        self._busy = False
        self._worker = None
        self._thread = None
        self._stop = threading.Event()
        self._selected_for_download = None
        self._pending_refresh = False
        self._pending_accept = False
        self._current_operation = None

        root = QVBoxLayout(self)
        intro = QLabel('Leia arquivos do seu Google Drive sem sincronizar toda a biblioteca. '
                       'A conexão e os downloads só ocorrem após sua ação.')
        intro.setWordWrap(True)
        root.addWidget(intro)
        top = QHBoxLayout()
        self.connect_button = QPushButton('Conectar conta…')
        self.connect_button.clicked.connect(self.connect_account)
        top.addWidget(self.connect_button)
        self.disconnect_button = QPushButton('Desconectar')
        self.disconnect_button.clicked.connect(self.disconnect_account)
        top.addWidget(self.disconnect_button)
        self.cached_button = QPushButton('Arquivos salvos (offline)')
        self.cached_button.clicked.connect(self.show_offline)
        top.addWidget(self.cached_button)
        top.addStretch()
        root.addLayout(top)

        nav = QHBoxLayout()
        self.up_button = QPushButton('← Voltar')
        self.up_button.clicked.connect(self.go_up)
        nav.addWidget(self.up_button)
        self.location = ElidedLabel('Meu Drive')
        nav.addWidget(self.location, 1)
        self.refresh_button = QPushButton('Atualizar')
        self.refresh_button.clicked.connect(self.refresh)
        nav.addWidget(self.refresh_button)
        root.addLayout(nav)

        self.items = QListWidget()
        self.items.itemDoubleClicked.connect(self.activate)
        self.items.itemSelectionChanged.connect(self.sync_buttons)
        root.addWidget(self.items, 1)

        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel('Modo de abertura:'))
        self.open_mode = QComboBox()
        self.open_mode.addItem('Ler na nuvem (experimental; PDF/CBZ/ZIP)', 'remote')
        self.open_mode.addItem('Baixar para leitura offline (todos os formatos)', 'download')
        # Keep the already-approved Step 8 behavior as the default choice.
        self.open_mode.setCurrentIndex(1)
        self.open_mode.setToolTip('Na nuvem: utiliza pequenos blocos em memória e exige internet. '
                                  'Offline: baixa o arquivo completo no cache.')
        mode_row.addWidget(self.open_mode, 1)
        root.addLayout(mode_row)
        self.more_button = QPushButton('Carregar mais arquivos')
        self.more_button.clicked.connect(self.load_more)
        root.addWidget(self.more_button)
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        root.addWidget(self.progress)
        self.status = QLabel('Conecte-se para listar arquivos ou abra os arquivos já salvos offline.')
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        bottom = QHBoxLayout()
        self.cancel_button = QPushButton('Cancelar download')
        self.cancel_button.clicked.connect(self.cancel_download)
        bottom.addWidget(self.cancel_button)
        bottom.addStretch()
        self.open_button = QPushButton('Abrir no Reader')
        self.open_button.clicked.connect(self.activate_current)
        bottom.addWidget(self.open_button)
        close = QPushButton('Fechar')
        close.clicked.connect(self.reject)
        bottom.addWidget(close)
        root.addLayout(bottom)
        self.sync_buttons()

    def _run(self, operation, **kwargs):
        if self._busy:
            return
        self._busy = True
        self._current_operation = operation
        if operation != "download":
            self._selected_for_download = None
        self._stop = threading.Event()
        self.progress.setVisible(operation == 'download')
        self.progress.setValue(0)
        self.status.setText({'connect': 'Aguardando autorização no navegador…',
                             'list': 'Carregando arquivos…',
                             'download': 'Baixando arquivo para o cache local…',
                             'remote': 'Conferindo versão e preparando a leitura remota…'}[operation])
        self._thread = QThread(self)
        self._worker = _DriveWorker(operation, self.session, stop=self._stop, **kwargs)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.succeeded.connect(self._success)
        self._worker.failed.connect(self._failure)
        self._worker.progress.connect(self.progress.setValue)
        self._worker.succeeded.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._worker.cancelled.connect(self._cancelled)
        self._worker.cancelled.connect(self._thread.quit)
        self._thread.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._worker_finished)
        self.sync_buttons()
        self._thread.start()

    @Slot()
    def _worker_finished(self):
        self._busy = False
        self._worker = None
        self._thread = None
        self._current_operation = None
        self._selected_for_download = None
        self.progress.setVisible(False)
        if self._pending_accept:
            self._pending_accept = False
            self.accept()
            return
        if self._pending_refresh:
            self._pending_refresh = False
            self.refresh()
            return
        self.sync_buttons()

    def connect_account(self):
        stored = self.settings.value('drive/oauth_json', '', str)
        path, _ = QFileDialog.getOpenFileName(self, 'Selecionar credenciais OAuth desktop',
                                             stored, 'Credenciais OAuth (*.json)')
        if not path:
            return
        self.settings.setValue('drive/oauth_json', path)
        self._run('connect', oauth_path=path)

    def disconnect_account(self):
        if self._busy:
            return
        try:
            self.session.disconnect()
            message = 'Sessão local removida. A revogação total pode ser feita na Conta Google.'
        except DriveError as error:
            message = ('Conexão encerrada. A sessão salva pode permanecer no dispositivo. '
                       + failure('CMX-NETWORK-001', error))
        self.items.clear()
        self.folders = [('root', 'Meu Drive')]
        self._offline = False
        self._next_token = None
        self.status.setText(message)
        self.sync_buttons()

    def refresh(self):
        if self._busy:
            return
        if self._offline:
            self.show_offline()
            return
        if not self.session.browser:
            QMessageBox.information(self, 'Google Drive',
                'Conecte sua conta primeiro, ou use Arquivos salvos (offline).')
            return
        self.items.clear()
        self._next_token = None
        self._run('list', folder=self.folders[-1][0])

    def load_more(self):
        if self._next_token and not self._busy:
            self._run('list', folder=self.folders[-1][0], token=self._next_token)

    def _append_entries(self, entries: list[DriveEntry]):
        for entry in entries:
            label = ('📁  ' if entry.is_folder else '📄  ') + entry.name
            if not entry.is_folder and entry.size:
                label += f'  ({entry.size / (1024*1024):.1f} MiB)'
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, ('drive', entry))
            item.setToolTip('Pasta' if entry.is_folder else 'Abrir somente leitura')
            self.items.addItem(item)

    @Slot(str, object)
    def _success(self, operation, result):
        if operation == 'connect':
            self._offline = False
            self.folders = [('root', 'Meu Drive')]
            self._pending_refresh = True
            return
        if operation == 'list':
            entries, self._next_token = result
            self._append_entries(entries)
            self.status.setText(f'{self.items.count()} itens compatíveis nesta pasta. '
                                'Ler na nuvem exige internet; para OCR, PDF adaptável ou leitura offline, '
                                'utilize Baixar para leitura offline.')
        elif operation == 'remote':
            self.remote_document = result
            self.file_to_open = result.marker
            self.file_display_name = result.item.name
            self._pending_accept = True
        elif operation == 'download':
            path = Path(result)
            self.file_to_open = path
            self.file_display_name = self._selected_for_download.name
            self._pending_accept = True
        self.sync_buttons()

    @Slot()
    def _cancelled(self):
        self.status.setText('Download cancelado.')

    @Slot(str)
    def _failure(self, error):
        self.status.setText(error)
        QMessageBox.warning(self, 'Google Drive', error)
        self.sync_buttons()

    def enter_folder(self, item):
        self.folders.append((item.id, item.name))
        self._offline = False
        self.location.setText(' / '.join(title for _, title in self.folders))
        self.refresh()

    def go_up(self):
        if self._busy:
            return
        if self._offline:
            self._offline = False
            self.location.setText(' / '.join(title for _, title in self.folders))
            if self.session.browser:
                self.refresh()
            else:
                self.items.clear()
                self.status.setText('Conecte sua conta para navegar no Drive.')
        elif len(self.folders) > 1:
            self.folders.pop()
            self.location.setText(' / '.join(title for _, title in self.folders))
            self.refresh()
        self.sync_buttons()

    def show_offline(self):
        if self._busy:
            return
        self._offline = True
        self.items.clear()
        self._next_token = None
        self.location.setText('Arquivos salvos no computador')
        for name, path in cached_documents(self.cache_root):
            item = QListWidgetItem('📄  ' + name)
            item.setData(Qt.ItemDataRole.UserRole, ('cached', str(path), name))
            self.items.addItem(item)
        self.status.setText(f'{self.items.count()} arquivo(s) disponíveis offline. '
                            'Os arquivos originais do Drive não são alterados.')
        self.sync_buttons()

    def activate_current(self):
        selected = self.items.currentItem()
        if selected:
            self.activate(selected)

    def activate(self, selected):
        if self._busy:
            return
        data = selected.data(Qt.ItemDataRole.UserRole)
        if not data:
            return
        if data[0] == 'cached':
            self.file_to_open = Path(data[1])
            self.file_display_name = data[2]
            self.accept()
            return
        entry = data[1]
        if entry.is_folder:
            self.enter_folder(entry)
        else:
            self._selected_for_download = entry
            mode = self.open_mode.currentData()
            if mode == 'remote':
                if entry.extension not in REMOTE_EXTENSIONS:
                    QMessageBox.information(self, 'Leitura remota',
                        'Neste passo, a leitura por intervalos é oferecida apenas para PDF, CBZ e ZIP. '
                        'Selecione Baixar para leitura offline para EPUB e CBR/RAR.')
                    return
                self._run('remote', item=entry, cache_root=self.cache_root)
            else:
                self._run('download', item=entry, cache_root=self.cache_root)

    def cancel_download(self):
        if self._busy and self._selected_for_download:
            self._stop.set()
            self.status.setText('Cancelando após o bloco de download atual…')

    def sync_buttons(self):
        selected = self.items.currentItem()
        data = selected.data(Qt.ItemDataRole.UserRole) if selected else None
        self.open_button.setEnabled(bool(data) and not self._busy)
        self.connect_button.setEnabled(not self._busy)
        self.disconnect_button.setEnabled(not self._busy and bool(self.session.browser))
        self.cached_button.setEnabled(not self._busy)
        self.up_button.setEnabled(not self._busy and (self._offline or len(self.folders) > 1))
        self.refresh_button.setEnabled(not self._busy and (self._offline or bool(self.session.browser)))
        self.more_button.setVisible(bool(self._next_token) and not self._offline)
        self.more_button.setEnabled(bool(self._next_token) and not self._busy)
        self.cancel_button.setVisible(self._busy and self._current_operation == 'download')
        self.open_mode.setEnabled(not self._busy and not self._offline)

    def done(self, result):
        if self._busy:
            self.status.setText('Há uma tarefa em andamento. Aguarde a conclusão ou cancele o download.')
            return
        super().done(result)
