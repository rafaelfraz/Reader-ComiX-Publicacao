"""Optional Reader.ComiX 2 translation UI. All costly operations run in QThread."""
from __future__ import annotations


from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox, QDockWidget, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from ..translation.engine import OllamaTranslator
from ..translation.store import TranslationStore
from ..formats.pdf import PdfBook, FixedEpubBook
from ..runtime_log import failure
from ..error_codes import message_with_code
import sqlite3

CANCELLED = 'Tarefa cancelada pelo usuário.'


class TranslationTask(QThread):
    completed = Signal(object, str)
    detail = Signal(str)

    def __init__(self, kind, data, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.data = data

    def run(self):
        try:
            if self.kind == 'models':
                result = OllamaTranslator(timeout=8).installed_models()
            elif self.kind == 'translate':
                result = OllamaTranslator(timeout=90).translate(**self.data)
            else:
                raise ValueError('A tarefa solicitada não existe.')
            if self.isInterruptionRequested():
                self.completed.emit(None, CANCELLED)
            else:
                self.completed.emit(result, '')
        except Exception as error:
            message = CANCELLED if self.isInterruptionRequested() else failure('CMX-NETWORK-001', error)
            self.completed.emit(None, message)


class TranslationDock(QDockWidget):
    """A page-scoped, editable side-panel; documents are never rewritten."""

    def __init__(self, reader):
        super().__init__('Tradução de PDF (experimental)', reader)
        self.reader = reader
        self.store = TranslationStore(reader.library.db)
        self.job = None
        self.job_kind = None
        self.job_context = None
        self.book_id = None
        self.setObjectName('translationDock')
        self.setMinimumWidth(355)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(7)
        notice = QLabel('Tradução de PDF com Ollama local (opcional). O documento original nunca é alterado.')
        notice.setWordWrap(True)
        layout.addWidget(notice)
        line = QHBoxLayout()
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.setMinimumWidth(170)
        self.model.setToolTip('Modelo instalado no Ollama local. Exemplo: qwen2.5:3b')
        self.model.setCurrentText('')
        line.addWidget(QLabel('Modelo:'))
        line.addWidget(self.model, 1)
        find_models = QPushButton('Procurar')
        find_models.clicked.connect(self.list_models)
        line.addWidget(find_models)
        layout.addLayout(line)
        line = QHBoxLayout()
        self.src_lang = QComboBox()
        self.dst_lang = QComboBox()
        for code,label in [('auto','Auto'),('pt','Português'),('en','Inglês'),('es','Espanhol'),
                           ('fr','Francês'),('de','Alemão'),('ja','Japonês'),('ko','Coreano'),
                           ('zh','Chinês'),('ru','Russo'),('ar','Árabe'),('el','Grego')]:
            self.src_lang.addItem(label, code)
            if code != 'auto':
                self.dst_lang.addItem(label, code)
        self.dst_lang.setCurrentIndex(0)
        line.addWidget(QLabel('De:')); line.addWidget(self.src_lang)
        line.addWidget(QLabel('Para:')); line.addWidget(self.dst_lang)
        layout.addLayout(line)
        self.from_selection = QPushButton('Traduzir seleção do PDF')
        self.from_selection.clicked.connect(self.translate_selection)
        layout.addWidget(self.from_selection)
        self.from_page = QPushButton('Traduzir página atual do PDF')
        self.from_page.clicked.connect(self.translate_pdf_page)
        layout.addWidget(self.from_page)
        self.translate_one = QPushButton('Traduzir entrada selecionada')
        self.translate_one.clicked.connect(self.translate_selected)
        layout.addWidget(self.translate_one)
        self.caption = QLabel('Abra um PDF com texto selecionável para começar.')
        self.caption.setWordWrap(True)
        layout.addWidget(self.caption)
        self.entries = QListWidget()
        self.entries.setMinimumHeight(110)
        self.entries.currentItemChanged.connect(self.select_entry)
        layout.addWidget(self.entries, 1)
        layout.addWidget(QLabel('Texto original (editável)'))
        self.source_text = QPlainTextEdit()
        self.source_text.setMaximumHeight(105)
        layout.addWidget(self.source_text)
        layout.addWidget(QLabel('Tradução (editável)'))
        self.target_text = QPlainTextEdit()
        self.target_text.setMaximumHeight(125)
        layout.addWidget(self.target_text)
        actions=QHBoxLayout()
        save=QPushButton('Salvar edição')
        save.clicked.connect(self.save_entry)
        actions.addWidget(save)
        copy=QPushButton('Copiar tradução')
        copy.clicked.connect(self.copy_translation)
        actions.addWidget(copy)
        delete=QPushButton('Excluir')
        delete.clicked.connect(self.delete_entry)
        actions.addWidget(delete)
        layout.addLayout(actions)
        self.cancel = QPushButton('Cancelar próxima tradução')
        self.cancel.clicked.connect(self.cancel_task)
        self.cancel.hide()
        layout.addWidget(self.cancel)
        scroller = QScrollArea()
        scroller.setWidgetResizable(True)
        scroller.setWidget(container)
        self.setWidget(scroller)
        self.visibilityChanged.connect(lambda visible: self.refresh_page() if visible else None)
        self._set_controls()

    def is_working(self):
        return self.job is not None and self.job.isRunning()

    def sync_page(self):
        state=(self._current_book_id(),self.reader.index)
        if getattr(self,'_displayed_context',None)!=state and not self.is_working():
            self.refresh_page()

    def _set_controls(self):
        kind = self._kind()
        idle = not self.is_working()
        self.from_selection.setEnabled(idle and kind == 'pdf')
        self.from_page.setEnabled(idle and kind == 'pdf')
        self.translate_one.setEnabled(idle and self.entries.currentItem() is not None)
        self.cancel.setVisible(not idle)

    def _kind(self):
        book = self.reader.book
        if isinstance(book, PdfBook) and not isinstance(book, FixedEpubBook):
            return 'pdf'
        return None

    def _current_book_id(self):
        if not self.reader.current_path:
            return None
        row = self.reader.library.get(self.reader.current_path)
        return row['book_id'] if row and row['book_id'] else None

    def bind_document(self):
        self.book_id = self._current_book_id()
        self.refresh_page()

    def refresh_page(self):
        if self.is_working():
            return
        book_id=self._current_book_id()
        if not book_id:
            self.entries.clear(); self.book_id=None
            self.caption.setText('Abra um PDF para traduzir.')
            self._set_controls()
            return
        self.book_id=book_id
        page=self.reader.index
        self._displayed_context=(book_id,page)
        selected_id=self._selected_id()
        self.entries.blockSignals(True)
        self.entries.clear()
        for row in self.store.list(book_id,page):
            status = '✓' if row['translated'] else '·'
            label = row['source'].replace('\n',' ')[:55]
            item=QListWidgetItem(f"{status} Pág. {row['page']+1} — {label}")
            item.setData(Qt.ItemDataRole.UserRole,row['id'])
            item.setToolTip(f"{row['kind']}: {row['source'][:400]}")
            self.entries.addItem(item)
            if row['id'] == selected_id:
                self.entries.setCurrentItem(item)
        self.entries.blockSignals(False)
        if self.entries.currentItem() is None and self.entries.count():
            self.entries.setCurrentRow(0)
        elif not self.entries.count():
            self.source_text.clear();self.target_text.clear()
        self.select_entry(self.entries.currentItem(), None)
        self.caption.setText(f'Página {page+1} · {self.entries.count()} entrada(s) salva(s)')
        self._set_controls()

    def _selected_id(self):
        item=self.entries.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def select_entry(self, current, previous):
        if self.is_working():
            return
        row=self.store.get(self._selected_id(),self.book_id) if self.book_id and self._selected_id() else None
        self.source_text.setPlainText(row['source'] if row else '')
        self.target_text.setPlainText(row['translated'] if row else '')
        self._set_controls()

    def _task(self, kind, data, *, context=None):
        if self.is_working():
            QMessageBox.information(self,'Tradução em andamento','Conclua ou cancele a tarefa atual.')
            return
        self.job=TranslationTask(kind,data,self)
        self.job_kind=kind
        self.job_context=context or (self._current_book_id(),self.reader.index)
        self.job.completed.connect(self._job_completed)
        self.job.finished.connect(self.job.deleteLater)
        self.job.detail.connect(self.caption.setText)
        self.job.start()
        self.caption.setText('Processando em segundo plano…')
        self._set_controls()

    def list_models(self):
        self._task('models',{})

    def _model_args(self):
        model=self.model.currentText().strip()
        if not model:
            QMessageBox.information(self,'Modelo local necessário',
                'Instale/inicie o Ollama, baixe um modelo compatível e clique em Procurar.\n'
                'O Reader não baixa nem inicia modelos automaticamente.')
            return None
        return {'source_lang':self.src_lang.currentData(),
                'target_lang':self.dst_lang.currentData(),'model':model}

    def _start_translation(self, source, entry_id):
        args=self._model_args()
        if args is None:
            return
        args['source']=source
        self._task('translate',args,context=(self._current_book_id(),self.reader.index,entry_id))

    def translate_selection(self):
        if self._kind()!='pdf':return
        frag=self.reader.selected_fragment()
        if not frag:return
        page,source,boxes=frag
        if not source.strip():return
        args=self._model_args()
        if args is None:return
        try:
            from ..translation.engine import safe_translation_text
            safe_translation_text(source)
            entry_id=self.store.insert(self._current_book_id(),page,'pdf_selection',source,
                                       source_lang=args['source_lang'],target_lang=args['target_lang'],model=args['model'])
        except Exception as error:
            QMessageBox.warning(self,'Não foi possível preparar a tradução',
                failure('CMX-STORAGE-001' if isinstance(error, sqlite3.Error) else 'CMX-NETWORK-001', error));return
        self.refresh_page()
        self._select_by_id(entry_id)
        self._task('translate',dict(source=source,**args),context=(self._current_book_id(),page,entry_id))

    def translate_pdf_page(self):
        if self._kind()!='pdf':return
        try:
            page=self.reader.index
            source=self.reader.book.text(page)
            args=self._model_args()
            if args is None:return
            from ..translation.engine import safe_translation_text
            safe_translation_text(source)
            entry_id=self.store.insert(self._current_book_id(),page,'pdf_page',source,
                                       source_lang=args['source_lang'],target_lang=args['target_lang'],model=args['model'])
        except Exception as error:
            QMessageBox.warning(self,'Não foi possível preparar a tradução',
                failure('CMX-STORAGE-001' if isinstance(error, sqlite3.Error) else 'CMX-NETWORK-001', error));return
        self.refresh_page();self._select_by_id(entry_id)
        self._task('translate',dict(source=source,**args),context=(self._current_book_id(),page,entry_id))

    def translate_selected(self):
        entry_id=self._selected_id()
        if not entry_id or not self.book_id:return
        row=self.store.get(entry_id,self.book_id)
        if row is None:return
        # Source edits are saved before translation; translated result remains editable.
        if not self.save_entry(silent=True):return
        self._start_translation(self.source_text.toPlainText(),entry_id)

    def _select_by_id(self, entry_id):
        for i in range(self.entries.count()):
            item=self.entries.item(i)
            if item.data(Qt.ItemDataRole.UserRole)==entry_id:
                self.entries.setCurrentItem(item)
                break

    def _job_completed(self, result, error):
        kind=self.job_kind
        context=self.job_context
        self.job=None; self.job_kind=None;self.job_context=None
        if error:
            if error == CANCELLED:
                self.caption.setText(CANCELLED)
                self._set_controls()
                return
            message = message_with_code('CMX-NETWORK-001')
            if error != message:
                failure('CMX-NETWORK-001', RuntimeError())
            self.caption.setText('Falha: ' + message)
            QMessageBox.warning(self,'Tradução/Reconhecimento',message)
            self._set_controls()
            return
        if kind=='models':
            current=self.model.currentText().strip()
            self.model.clear()
            self.model.addItems(result)
            if current and current not in result:
                self.model.addItem(current)
            if current:self.model.setCurrentText(current)
            self.caption.setText(f'{len(result)} modelo(s) local(is) encontrado(s).')
            self._set_controls()
            return
        # Avoid writing results to a different book while a task is running.
        if not context or context[0] != self._current_book_id():
            self.caption.setText('Tarefa concluída para outro livro; resultado descartado.')
            self._set_controls();return
        if kind=='translate':
            book_id,page,entry_id=context
            try:
                row = self.store.get(entry_id, book_id)
                if row:
                    if not self.store.update(entry_id, book_id, source=row['source'], translated=result):
                        raise ValueError('Missing entry')
                    self.refresh_page()
                    self._select_by_id(entry_id)
                    self.caption.setText('Tradução local concluída. Revise e salve ajustes.')
                else:
                    self.caption.setText('Trecho removido. Resultado descartado.')
            except (sqlite3.Error, OSError, ValueError) as error:
                self.caption.setText(failure('CMX-STORAGE-001', error))
        self._set_controls()

    def save_entry(self, silent=False):
        entry_id=self._selected_id()
        if not entry_id or not self.book_id:
            return False
        source=self.source_text.toPlainText()
        translated=self.target_text.toPlainText()
        try:
            if not self.store.update(entry_id,self.book_id,source=source,translated=translated):
                raise ValueError('Missing entry')
        except Exception as error:
            QMessageBox.warning(self,'Não foi possível salvar',
                failure('CMX-STORAGE-001', error));return False
        self.refresh_page();self._select_by_id(entry_id)
        if not silent:self.caption.setText('Edição salva somente no banco local.')
        return True

    def delete_entry(self):
        entry_id=self._selected_id()
        if not entry_id or not self.book_id:return
        if QMessageBox.question(self,'Excluir tradução','Excluir esta entrada de tradução?') != QMessageBox.StandardButton.Yes:
            return
        try:
            if not self.store.remove(entry_id,self.book_id):
                raise ValueError('Missing entry')
            self.refresh_page()
        except (sqlite3.Error, OSError, ValueError) as error:
            self.caption.setText(failure('CMX-STORAGE-001', error))

    def copy_translation(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.target_text.toPlainText())
        self.caption.setText('Tradução copiada.')

    def cancel_task(self):
        if self.is_working():
            self.job.requestInterruption()
            self.caption.setText('Cancelamento solicitado. A operação atual pode terminar antes de cancelar.')
