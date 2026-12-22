"""Reader.ComiX — desktop coordination window (legacy Reader controller).

Reading engines, SQLite storage, Home and reusable UI widgets are now external
modules. Window behavior and labels are kept unchanged at this stage.
"""

import os
import tempfile
import base64
import json
import sqlite3
import sys
import time
from pathlib import Path
from .__version__ import __version__
from .runtime_log import report_error, failure, page_failure

from PySide6.QtCore import (
    Qt, QTimer, QSettings, QEvent, QSize, QPointF, QRectF, QPoint, QModelIndex,
)
from PySide6.QtGui import (
    QAction, QKeySequence, QPixmap, QPainter, QColor, QImage, QActionGroup, QPen, QIcon, QFont,
    QPalette, QTransform,
)
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QLabel, QMainWindow, QMessageBox, QScrollArea, QToolBar,
    QDockWidget, QWidget, QVBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
    QInputDialog, QStackedWidget, QAbstractSlider, QMenu, QFrame, QHBoxLayout, QToolButton,
    QColorDialog, QGridLayout, QSlider, QProgressDialog, QDialog, QComboBox, QFormLayout,
    QDialogButtonBox, QCheckBox, QWidgetAction,
)


# Release 2 / Etapa 2: extracted reading engines with unchanged public API.
from .reading.appearance import (
    READING_FONTS, READING_SIZES, READING_THEMES, READING_MARGINS,
    READING_ALIGNMENTS, validate_configuration, system_is_dark,
    reading_colors, reading_font_family, merge_text_rectangles,
)
from .reading.filters import filter_pixmap
from .reading.fixed_paper import darken_pdf_pixmap
from .reading.controls import (visible_filter_modes, visible_reader_tiles, wheel_zoom, same_highlight)
from .formats.comic import natural_key, configure_rar_backend, ComicArchive
from .formats.epub import (
    EpubFixedLayout, ReadingCancelled, EpubSelection, epub_xml, epub_local,
    EpubPackage, epub_css, EpubHtml, EpubTextDocument, EpubBook,
)
from .formats.pdf import PdfBook, FixedEpubBook, PdfReflowResources, PdfReflowBook
from .formats.common import document_fingerprint
from .formats.openers import TEXT_BOOKS, open_document


FILTERS = {'original': 'Original / papel branco', 'dark': 'Fundo escuro', 'bw': 'Preto e branco destacado',
           'sepia': 'Sépia', 'vivid': 'Vívido', 'sharp': 'Nítido'}


# OpenDyslexic removed in Release 2 / Etapa 6; previous release preserved in baseline archive.

# Horizontal margins in page points. Medium preserves the approved v08.2 layout.

from .storage.library import Library, StorageRuntime

# Etapa 2C: widgets and Home are imported from dedicated UI modules.
from .ui.theme import (BRAND_LOGO, HIGHLIGHT_COLORS, brand_colors,
                       interface_stylesheet, reader_icon)
from .ui.widgets import SelectionPopup, PageLabel, ContinuousView
from .ui.home import CoverDelegate, LibraryHome
from .ui.status import display_name as safe_name, safe_message


from .reading.diagnostics import measured

class Reader(QMainWindow):
    def __init__(self, db_path=None):
        super().__init__()
        self.library = Library(db_path, runtime=StorageRuntime(
            document_fingerprint=document_fingerprint,
            validate_configuration=validate_configuration,
            pdf_reflow_type=PdfReflowBook,
            reading_fonts=READING_FONTS,
            reading_sizes=READING_SIZES,
            reading_themes=READING_THEMES,
            reading_margins=READING_MARGINS,
            reading_alignments=READING_ALIGNMENTS,
            filters=FILTERS,
        ))
        from .reading.document_session import create
        self._sessions, self._backend = create()
        from .runtime_log import set_backend
        set_backend(self._backend)
        self._opening = False
        self.closed = False
        self.current_path = None
        self._active_remote_document = None
        # Asynchronous CBZ page completion is polled on Qt's event loop; no
        # Google Drive request is allowed to run inside load_display().
        self._remote_page_timer = QTimer(self)
        self._remote_page_timer.setInterval(130)
        self._remote_page_timer.timeout.connect(self._refresh_remote_pages)
        self.storage_warning = False
        self.book = None
        self.index = 0
        self.original = QPixmap()
        self.scale = 1.0
        self.fit = True
        self.width_fit = False
        self.width_before = None
        self.filter_mode = 'original'
        self.filter_strength = 100
        self.wheel_remainder = 0.0
        self.zoom_wheel_remainder = 0.0
        self.last_open_metrics = {}
        self.continuous = False
        self.scroll_fraction = 0.0
        self.progress_timer = QTimer(self)
        self.progress_timer.setSingleShot(True)
        self.progress_timer.setInterval(350)
        self.progress_timer.timeout.connect(self.save_progress)
        self.double_page = False
        self.rtl = False
        self.cover_alone = True
        self.display_indices = []
        self.page_regions = []
        self.selection = None
        self.selection_start = None
        self.dragging_text = False
        self.annotation_rows = []
        self.search_hits = []
        self.search_selections, self.search_anchors = [], []
        if hasattr(self, 'search_results'):
            self.search_results.clear()
        self.search_by_page = {}
        self.search_index = -1
        self.setWindowTitle(f"Reader Comix {__version__} — Biblioteca e leitor")
        self.resize(1100, 800)

        self.page = PageLabel(self)
        self.page.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page.setStyleSheet("color: #e6e6e6; background: #24272c; font-size: 18px;")
        self.page.resize(600, 400)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.page)
        # Layouts and docks resize the viewport independently of the main window.
        self._fit_geometry = None
        self._fit_timer = QTimer(self)
        self._fit_timer.setSingleShot(True)
        self._fit_timer.timeout.connect(self._refit_paged_viewport)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.setStyleSheet("QScrollArea { background: #24272c; border: none; }")
        self.flow = ContinuousView()
        self.flow.transform = self.transform_page
        self.flow.overlay = self.paint_annotations
        self.flow.positionChanged.connect(self.continuous_scrolled)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.scroll)
        self.stack.addWidget(self.flow)
        self.screens = QStackedWidget()
        self.reading_screen = QWidget()
        self.reading_screen.setObjectName('readingScreen')
        self.reader_root = QVBoxLayout(self.reading_screen)
        self.reader_root.setContentsMargins(8, 8, 8, 8)
        self.reading_layout = QHBoxLayout()
        self.reader_root.addLayout(self.reading_layout, 1)
        self.reading_layout.setContentsMargins(0,0,0,0)
        self.reading_layout.setSpacing(0)
        self.reading_layout.addWidget(self.stack,1)
        from PySide6.QtWidgets import QGraphicsDropShadowEffect
        self.page_shadow = QGraphicsDropShadowEffect(self.page)
        self.page_shadow.setBlurRadius(18)
        self.page_shadow.setOffset(0, 4)
        self.page_shadow.setColor(QColor(0, 0, 0, 165))
        self.page.setGraphicsEffect(self.page_shadow)
        self.screens.addWidget(self.reading_screen)
        self.setCentralWidget(self.screens)
        for widget in (self.page, self.scroll.viewport(), self.flow.viewport(), self.flow, self.scroll):
            widget.installEventFilter(self)

        bar = QToolBar("Leitura")
        self.reading_bar = bar
        bar.setMovable(False)
        self.addToolBar(bar)

        def action(text, callback, shortcuts):
            item = QAction(text, self)
            item.setShortcuts([QKeySequence(key) for key in shortcuts])
            item.triggered.connect(lambda checked=False: callback())
            bar.addAction(item)
            self.addAction(item)
            return item

        action("Biblioteca", self.show_home, [])
        action("Abrir arquivo", self.choose_file, ["Ctrl+O"])
        action("Google Drive", self.open_drive, ["Ctrl+Shift+G"])
        bar.addSeparator()
        self.previous = action("← Anterior", lambda: self.navigate(-1), ["Left", "PgUp"])
        self.next = action("Próxima →", lambda: self.navigate(1), ["Right", "PgDown"])
        bar.addSeparator()
        self.zoom_out = action("Zoom −", lambda: self.zoom(1 / 1.25), ["Ctrl+-"])
        self.zoom_in = action("Zoom +", lambda: self.zoom(1.25), ["Ctrl++", "Ctrl+="])
        self.actual = action("100%", self.actual_size, ["Ctrl+0"])
        self.fitted = action("Ajustar à janela", self.fit_page, ["Ctrl+1"])
        bar.addSeparator()
        self.bookmark = action("Marcar página", self.toggle_bookmark, ["Ctrl+D"])
        self.jump = action("Ir à página", self.jump_to_page, ["Ctrl+G"])
        self.make_library_panel()
        self.make_reading_menu()
        self.make_wasd_shortcuts()
        self.make_image_menu()
        self.make_pdf_menu()
        self.make_translation_menu()
        self.make_annotations_panel()
        self.selection_popup = SelectionPopup(self)
        self.counter = QLabel()
        self.statusBar().addPermanentWidget(self.counter)
        self.make_brand_menu()
        self.make_reader_sidebar()
        self.apply_reader_theme()
        QApplication.styleHints().colorSchemeChanged.connect(self.schedule_reader_theme)
        QApplication.instance().paletteChanged.connect(self.schedule_reader_theme)
        self.update_controls()
        self.refresh_library()
        self.home = LibraryHome(self)
        self.screens.addWidget(self.home)
        self.apply_brand()
        self.show_home()

    def make_brand_menu(self):
        menu = self.menuBar().addMenu('Identidade visual')
        self.brand_menu = menu
        for title, key, options, default in [
            ('Cor de destaque', 'accent', [('Vermelho', 'red'), ('Amarelo', 'yellow')], 'yellow'),
            ('Fundo da interface', 'background', [('Grafite', 'dark'), ('Preto profundo', 'black')], 'dark')]:
            sub = menu.addMenu(title)
            group = QActionGroup(self)
            group.setExclusive(True)
            for label, value in options:
                action = sub.addAction(label)
                action.setCheckable(True)
                action.setChecked(QSettings('CMX','CMX').value('brand091/'+key, default) == value)
                group.addAction(action)
                action.triggered.connect(lambda checked=False, k=key, v=value: self.change_brand(k,v))

    def change_brand(self, key, value):
        QSettings('CMX','CMX').setValue('brand091/'+key, value)
        self.apply_brand()

    def apply_brand(self):
        app = QApplication.instance()
        app.setStyle('Fusion')
        palette = app.palette()
        for role, color in [(QPalette.ColorRole.Window, brand_colors()[0]),
                            (QPalette.ColorRole.WindowText, '#f3f3f5'),
                            (QPalette.ColorRole.Base, '#171719'),
                            (QPalette.ColorRole.Text, '#f3f3f5'),
                            (QPalette.ColorRole.Button, '#303034'),
                            (QPalette.ColorRole.ButtonText, '#f3f3f5'),
                            (QPalette.ColorRole.Highlight, brand_colors()[1]),
                            (QPalette.ColorRole.HighlightedText, '#111111')]:
            palette.setColor(role, QColor(color))
        app.setPalette(palette)
        app.setStyleSheet(interface_stylesheet())
        pix = QPixmap()
        pix.loadFromData(base64.b64decode(BRAND_LOGO))
        app.setWindowIcon(QIcon(pix))
        self.setWindowIcon(QIcon(pix))
        self._reader_theme = None
        self.apply_reader_theme()
        for button in self.findChildren(QPushButton):
            button.setProperty('primary', button.text() in ('Abrir arquivo', 'Adicionar títulos', 'Reconhecer texto', 'Iniciar OCR'))
            button.style().unpolish(button)
            button.style().polish(button)
    def show_ocr_dialog(self):
        from .formats.ocr import find_tesseract, tesseract_languages, ocr_page_numbers
        if not isinstance(self.book,(PdfBook,PdfReflowBook)) or isinstance(self.book,FixedEpubBook):return
        original=self.book.split_page(self.index)[0] if isinstance(self.book,PdfReflowBook) else self.index
        total=self.book.source_count if isinstance(self.book,PdfReflowBook) else len(self.book.pages)
        dialog=QDialog(self);dialog.setWindowTitle('OCR e documentos difíceis');dialog.setMinimumWidth(520)
        layout=QVBoxLayout(dialog)
        note=QLabel('Reconheça texto de páginas digitalizadas ou refaça uma extração defeituosa. '
            'O processamento é local e o PDF original permanece intacto. Confira o resultado antes de citar ou copiar.');note.setWordWrap(True);layout.addWidget(note)
        engine=QLineEdit(find_tesseract());engine.setAccessibleName('Executável Tesseract')
        browse=QPushButton('Localizar Tesseract…');row=QHBoxLayout();row.addWidget(engine,1);row.addWidget(browse);layout.addLayout(row)
        status=QLabel();status.setWordWrap(True);layout.addWidget(status)
        download = QLabel('<a style="color:#80baff" href="https://github.com/tesseract-ocr/tesseract/releases">Baixar Tesseract OCR — versões oficiais</a>')
        download.setOpenExternalLinks(True)
        download.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        layout.addWidget(download)
        link=QLabel('<a href="https://tesseract-ocr.github.io/tessdoc/Installation.html">Instalação do Tesseract e dos idiomas</a>')
        link.setOpenExternalLinks(True);layout.addWidget(link)
        form=QFormLayout();language=QComboBox();language.setAccessibleName('Idioma do OCR')
        scope=QComboBox();scope.setAccessibleName('Páginas do OCR')
        for text,key in [(f'Página atual (original {original+1})','current'),('Páginas sem texto legível','missing'),('Intervalo de páginas','range'),('Todas as páginas (refazer texto)','all')]:scope.addItem(text,key)
        interval=QLineEdit(str(original+1));interval.setPlaceholderText('1-3, 5, 8');interval.setEnabled(False)
        scope.currentIndexChanged.connect(lambda:interval.setEnabled(scope.currentData()=='range'))
        segmentation=QComboBox();segmentation.setAccessibleName('Diagramação para OCR')
        for text,key in [('Automática (blocos e colunas)',3),('Uma coluna',4),('Um bloco de texto',6),('Texto esparso',11)]:segmentation.addItem(text,key)
        dpi=QComboBox()
        for value in (150,200,300):dpi.addItem(f'{value} dpi',value)
        dpi.setCurrentIndex(2)
        rotation=QComboBox();rotation.setAccessibleName('Rotação para OCR')
        for value in (0,90,180,270):rotation.addItem('Sem rotação' if not value else f'{value}° no sentido horário',value)
        contrast=QCheckBox('Melhorar contraste antes de reconhecer');contrast.setChecked(True)
        for label,widget in [('Idioma',language),('Reconhecer',scope),('Páginas originais',interval),('Diagramação',segmentation),('Resolução',dpi),('Corrigir orientação',rotation)]:form.addRow(label,widget)
        layout.addLayout(form);layout.addWidget(contrast)
        hint=QLabel('Para páginas com cabeçalho legível e corpo digitalizado, escolha Página atual ou Intervalo. '
            'Gire a imagem se o texto estiver deitado. Tabelas e manuscritos podem exigir conferência no original.');hint.setWordWrap(True);layout.addWidget(hint)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        start=buttons.button(QDialogButtonBox.StandardButton.Ok);start.setText('Reconhecer texto')
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Cancelar')
        buttons.rejected.connect(dialog.reject);layout.addWidget(buttons)
        def refresh():
            language.clear()
            try:
                langs=tesseract_languages(engine.text().strip())
                if not langs:
                    raise ValueError('OCR languages unavailable')
                if 'por' in langs and 'eng' in langs:language.addItem('Português + inglês','por+eng')
                labels={'por':'Português','eng':'Inglês','spa':'Espanhol','fra':'Francês'}
                for name in langs:language.addItem(labels.get(name,name),name)
                start.setEnabled(True)
                status.setText('Idiomas detectados. O OCR pode ser cancelado durante o processamento.')
                if 'por' not in langs:
                    status.setText('Português não está instalado no Tesseract. Instale por.traineddata ou escolha outro idioma.')
            except (ValueError, OSError, RuntimeError) as error:
                status.setText(failure('CMX-OCR-001', error) + ' Confira o Tesseract e os idiomas instalados.')
                start.setEnabled(False)
        def choose():
            name,_=QFileDialog.getOpenFileName(dialog,'Localizar Tesseract',engine.text(),'Executável Tesseract (tesseract.exe tesseract);;Todos os arquivos (*)')
            if name:engine.setText(name);refresh()
        browse.clicked.connect(choose);engine.editingFinished.connect(refresh)
        result={}
        def accept():
            try:
                pages=ocr_page_numbers(interval.text(),total) if scope.currentData()=='range' else ([original] if scope.currentData()=='current' else list(range(total)))
                if not language.currentData():raise ValueError('Escolha um idioma instalado.')
                if not Path(engine.text().strip()).is_file():raise ValueError('Localize o executável Tesseract.')
            except ValueError as error:
                status.setText(failure('CMX-OCR-001', error));return
            result.update(executable=engine.text().strip(),language=language.currentData(),pages=pages,
                only_missing=scope.currentData()=='missing',psm=segmentation.currentData(),dpi=dpi.currentData(),
                rotation=rotation.currentData(),contrast=contrast.isChecked())
            QSettings('CMX','CMX').setValue('tesseract_path',result['executable']);dialog.accept()
        buttons.accepted.connect(accept);refresh()
        accepted=dialog.exec()==QDialog.DialogCode.Accepted
        dialog.deleteLater()
        if accepted:self.run_pdf_ocr(result)

    def run_pdf_ocr(self,options):
        from .formats.ocr import run_ocr_process, parse_ocr_tsv
        if not self.current_path or getattr(self,'_ocr_running',False):return
        if getattr(self, '_active_remote_document', None) is not None:
            QMessageBox.information(self, 'OCR no Google Drive',
                'Para reconhecer um PDF com Tesseract, escolha Baixar para leitura offline '
                'no painel do Google Drive. A leitura na nuvem não salva o PDF completo.')
            return
        path=self.current_path
        adapted=isinstance(self.book,PdfReflowBook)
        original=self.book.split_page(self.index)[0] if adapted else self.index
        query=self.find_field.text().strip()
        self.save_progress();self.search_timer.stop();self.search_debounce.stop();self.flow.stop_animation()
        self.selection_popup.hide();self._ocr_running=True
        progress=QProgressDialog('Preparando OCR…','Cancelar',0,len(options['pages'])+1,self)
        progress.setWindowTitle('OCR local');progress.setWindowModality(Qt.WindowModality.ApplicationModal)
        progress.setMinimumDuration(0);progress.setAutoClose(False);progress.setAutoReset(False)
        progress.show();QApplication.processEvents()
        completed=[];failed=[];empty=[];skipped=[];cancelled=False;changed=False
        try:
            import pymupdf
            fingerprint=document_fingerprint(path)
            with pymupdf.open(path) as source, tempfile.TemporaryDirectory(prefix='cmx-ocr-') as directory:
                for number,index in enumerate(options['pages']):
                    progress.setValue(number)
                    if progress.wasCanceled():raise ReadingCancelled()
                    page=source[index]
                    if options.get('only_missing'):
                        native=page.get_text()
                        legible=sum(c.isalnum() for c in native)
                        if legible>=12 and native.count('\ufffd')<=max(1,len(native)//5):
                            skipped.append(index);continue
                        if index in getattr(self.book,'ocr_records',{}):
                            skipped.append(index);continue
                    progress.setLabelText(f'Reconhecendo página original {index+1} de {len(source)}…\nConcluídas: {len(completed)}. Cancelar preserva as páginas já reconhecidas.')
                    QApplication.processEvents()
                    if progress.wasCanceled():raise ReadingCancelled()
                    try:
                        factor=min(options['dpi']/72,(20_000_000/max(1,page.rect.width*page.rect.height))**0.5,10000/max(page.rect.width,page.rect.height))
                        pix=page.get_pixmap(matrix=pymupdf.Matrix(factor,factor),alpha=False,colorspace=pymupdf.csRGB)
                        image_path=str(Path(directory)/'pagina.png')
                        if options['contrast']:
                            try:
                                from PIL import Image,ImageOps,ImageFilter
                            except ImportError as error:
                                raise ValueError('Instale Pillow para melhorar o contraste ou desmarque essa opção.') from error
                            image=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
                            image=ImageOps.autocontrast(ImageOps.grayscale(image),cutoff=1)
                            image=image.filter(ImageFilter.UnsharpMask(radius=1,percent=80,threshold=2))
                            if options['rotation']:image=image.rotate(-options['rotation'],expand=True)
                            image.save(image_path)
                        else:
                            image=QImage.fromData(pix.tobytes('png'))
                            if options['rotation']:image=image.transformed(QTransform().rotate(options['rotation']))
                            if not image.save(image_path):raise ValueError('Não foi possível preparar a imagem para OCR.')
                        args=[image_path,'stdout','-l',options['language'],'--dpi',str(round(factor*72)),
                              '--psm',str(options['psm']),'tsv']
                        output=run_ocr_process(options['executable'],args,progress)
                        record=parse_ocr_tsv(output,page.rect.width,page.rect.height,pix.width,pix.height,options['rotation'],
                            dict(language=options['language'],psm=options['psm'],dpi=round(factor*72),contrast=options['contrast']))
                        if not record['words']:empty.append(index);continue
                        self.library.save_ocr_page(path,fingerprint,index,record)
                        completed.append(index)
                    except ReadingCancelled:raise
                    except (ValueError,RuntimeError,OSError,sqlite3.Error) as error:
                        code = 'CMX-STORAGE-001' if isinstance(error, sqlite3.Error) else 'CMX-OCR-001'
                        failed.append((index, failure(code, error)))
                changed=document_fingerprint(path)!=fingerprint
        except ReadingCancelled:
            cancelled=True
        except Exception as error:
            failed.append((-1,failure('CMX-OCR-001', error)))
        finally:
            progress.close();self._ocr_running=False
        # Reload from the original file plus the validated text cache; no PDF is overwritten.
        if completed and not changed:
            self.open_book(path,pdf_adaptive=adapted,source_page=original)
        if query:
            self.search_pdf();self.find_field.setText(query);self._search_restore_page=self.index;self.start_pdf_search()
        outcome = 'interrompido' if cancelled else ('com falhas' if failed else 'concluído')
        lines=[f'OCR {outcome}: {len(completed)} página(s) reconhecida(s).']
        if skipped:lines.append(f'{len(skipped)} página(s) com texto disponível foram mantidas.')
        if empty:lines.append('Sem texto reconhecido nas páginas: '+', '.join(str(i+1) for i in empty[:30])+'. Tente outra rotação, contraste ou diagramação.')
        if changed:lines.append('O PDF foi alterado durante o processo. O OCR anterior não será aplicado à nova versão.')
        if failed:lines.append('Falhas: '+'; '.join((f'página {i+1}: ' if i>=0 else '')+msg for i,msg in failed[:5]))
        lines.append('Confira o texto reconhecido, especialmente nomes, números, tabelas e manuscritos.')
        message='\n\n'.join(lines)
        self.statusBar().showMessage(failed[0][1] if failed else lines[0],8000)
        summary=QMessageBox(self)
        summary.setWindowTitle('Resultado do OCR')
        summary.setIcon(QMessageBox.Icon.Information)
        summary.setText(message)
        activate=None
        if completed and not changed and not adapted:
            summary.setInformativeText('O texto reconhecido pode ser reorganizado. '
                'Deseja ativar agora o PDF adaptável? O arquivo original permanecerá intacto.')
            activate=summary.addButton('Ativar PDF adaptável',QMessageBox.ButtonRole.AcceptRole)
            summary.addButton('Permanecer no PDF original',QMessageBox.ButtonRole.RejectRole)
        else:
            summary.addButton(QMessageBox.StandardButton.Ok)
        summary.exec()
        if activate is not None and summary.clickedButton() is activate:
            self.toggle_pdf_adaptive(True)
        return dict(completed=completed,failed=failed,empty=empty,skipped=skipped,cancelled=cancelled)

    def toggle_pdf_adaptive(self,enabled):
        if not isinstance(self.book,(PdfBook,PdfReflowBook)) or isinstance(self.book,FixedEpubBook):
            return False
        enabled=bool(enabled)
        if enabled==isinstance(self.book,PdfReflowBook):return True
        original=self.book.split_page(self.index)[0] if isinstance(self.book,PdfReflowBook) else self.index
        path=self.current_path
        query=self.find_field.text().strip()
        success=self.open_book(path,pdf_adaptive=enabled,source_page=original)
        self.pdf_adaptive_action.setChecked(isinstance(self.book,PdfReflowBook))
        if success:
            if query:
                self.search_pdf()
                self.find_field.setText(query)
                self._search_restore_page=self.index
                self.start_pdf_search()
            self.statusBar().showMessage(('PDF adaptável ativado. Ajuste fonte, tamanho e margens em Aa — Aparência.'
                if enabled else 'PDF original restaurado. Suas anotações continuam salvas.'),7000)
        return success

    def remove_selected_highlight(self):
        if (not isinstance(self.book,TEXT_BOOKS) or QApplication.activeModalWidget()
                or self.screens.currentWidget()!=self.reading_screen):return
        focus=QApplication.focusWidget()
        if isinstance(focus,QLineEdit):return
        candidates=[r for r in self.annotation_rows if r['kind']=='highlight']
        chosen=[]
        if self.annotations_list.hasFocus():
            key=self.selected_annotation_id()
            chosen=[r for r in candidates if r['id']==key]
        elif self.selection:
            page,selected=self.selection
            if isinstance(self.book,EpubBook):
                for row in candidates:
                    anchor=json.loads(row['anchor']) if row['anchor'] else None
                    resolved=self.book.resolve_anchor(anchor)
                    if resolved and resolved[0]==selected.chapter and resolved[1]<selected.end and resolved[2]>selected.start:
                        chosen.append(row)
            else:
                selected_boxes=[poly.boundingRect() for poly in selected.bounds()]
                for row in candidates:
                    if row['page']==page and any(a.intersects(QRectF(*b)) and
                        a.intersected(QRectF(*b)).width()>0.5 for a in selected_boxes for b in json.loads(row['rectangles'])):
                        chosen.append(row)
        elif self.selection_start:
            page,point=self.selection_start
            for row in candidates:
                boxes=row.get('page_boxes',{row['page']:json.loads(row['rectangles'])}).get(page,[])
                if any(QRectF(*b).contains(point) for b in boxes):chosen.append(row)
        if not chosen:
            self.statusBar().showMessage('Para remover um destaque antigo, use o botão × da lista MARCADORES DESTE LIVRO, sem precisar selecionar o trecho.',7000)
            return
        def remove():
            with self.library.db:
                for row in chosen:
                    if row['comment']:
                        self.library.db.execute("UPDATE highlights SET kind='comment',color='#65b4ff' WHERE id=? AND path=?",
                            (row['id'],self.current_path))
                    else:
                        self.library.db.execute('DELETE FROM highlights WHERE id=? AND path=?',(row['id'],self.current_path))
        if self.storage_write(remove):
            self.selection_popup.dismiss()
            self.selection=self.selection_start=None
            self.refresh_annotations()
            message=f'{len(chosen)} destaque(s) retirado(s).'
            if any(r['comment'] for r in chosen):message+=' Comentários preservados como anotações.'
            self.statusBar().showMessage(message,5000)

    def show_appearance(self):
        if not self.book:
            return
        adaptable = isinstance(self.book, EpubBook)
        dialog = QDialog(self)
        dialog.setWindowTitle('Aa — Aparência')
        dialog.setMinimumWidth(460)
        dialog.setStyleSheet(interface_stylesheet())
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        typography = self.book.typography if adaptable else None
        family, size = typography or (None, 12)
        fonts, sizes, themes, margins, alignments = (QComboBox() for _ in range(5))
        fonts.addItem('Padrão adaptável (Arial, 12 pt)' if isinstance(self.book,PdfReflowBook) else 'Original do livro', None)
        for name in READING_FONTS:
            fonts.addItem(name, name)
            if not reading_font_family(name):
                fonts.setItemData(fonts.count()-1, 'Fonte indisponível; será usada uma alternativa do sistema.', Qt.ItemDataRole.ToolTipRole)
        fonts.setCurrentIndex(fonts.findData(family))
        for value in READING_SIZES:
            sizes.addItem(f'{value} pt', value)
        sizes.setCurrentIndex(sizes.findData(size))
        for key, label in READING_THEMES.items():
            themes.addItem(label, key)
        for key, (label, width) in READING_MARGINS.items():
            margins.addItem(label, key)
        for key, (label, flag) in READING_ALIGNMENTS.items():
            alignments.addItem(label, key)
        alignments.setCurrentIndex(alignments.findData(self.library.alignment(self.current_path)))
        theme, margin = self.library.appearance(self.current_path)
        themes.setCurrentIndex(themes.findData(theme))
        margins.setCurrentIndex(margins.findData(margin))
        for label, widget in [('Fonte', fonts), ('Tamanho', sizes), ('Tema', themes), ('Margens', margins), ('Alinhamento', alignments)]:
            widget.setAccessibleName(label)
            form.addRow(label, widget)
        fonts.setEnabled(adaptable)
        sizes.setEnabled(adaptable and family is not None)
        margins.setEnabled(adaptable)
        alignments.setEnabled(adaptable)
        themes.setEnabled(isinstance(self.book, TEXT_BOOKS))
        layout.addLayout(form)
        preview = QLabel()
        preview.setTextFormat(Qt.TextFormat.RichText)
        preview.setWordWrap(True)
        preview.setMinimumHeight(165)
        def update_preview():
            sizes.setEnabled(adaptable and fonts.currentData() is not None)
            bg, fg, _ = reading_colors(themes.currentData())
            padding = {'thin': 8, 'medium': 22, 'wide': 40}[margins.currentData()]
            preview.setStyleSheet(f'background:{bg};color:{fg};padding:12px {padding}px;border:1px solid #888;')
            alignment = alignments.currentData()
            css_alignment = 'left' if alignment == 'original' else alignment
            preview.setText(f'<p style="text-align:{css_alignment};">A leitura acompanha o seu ritmo. Fonte, cores e alinhamento tornam cada página mais confortável.</p>')
            preview.setFont(QFont(reading_font_family(fonts.currentData() or 'Arial', fallback=True) or 'sans-serif',
                                  min(16, sizes.currentData()) if fonts.currentData() else 14))
            dialog.adjustSize()
        for combo in (fonts, sizes, themes, margins, alignments):
            combo.currentIndexChanged.connect(update_preview)
        update_preview()
        layout.addWidget(preview)
        note = QLabel(('As margens ajustam o espaço nas laterais do texto. A posição de leitura e as preferências '
                       'ficam salvas para este livro. Escolha uma fonte para alterar o tamanho.') if adaptable else
                      'Este documento mantém a diagramação original. Ative PDF adaptável na lateral para ajustar fonte, margens e alinhamento. '
                      'No PDF original, o fundo escuro preserva imagens rasterizadas identificáveis. PDFs inteiramente digitalizados podem manter o fundo branco.')
        note.setWordWrap(True)
        layout.addWidget(note)
        staged = [self.reading_configuration()]
        presets = QComboBox()
        presets.setAccessibleName('Configurações salvas')
        load_button = QPushButton('Carregar')
        save_button = QPushButton('Salvar configuração…')
        preset_row = QHBoxLayout()
        preset_row.addWidget(presets, 1)
        preset_row.addWidget(load_button)
        layout.addLayout(preset_row)
        layout.addWidget(save_button)
        preset_status = QLabel('Inclui aparência, alinhamento, zoom, modo de leitura e filtros.')
        preset_status.setWordWrap(True)
        layout.addWidget(preset_status)
        def refresh_presets(selected=None):
            presets.clear()
            presets.addItem('Configurações salvas…', None)
            for row in self.library.presets():
                presets.addItem(row['name'], row['name'])
            presets.setCurrentIndex(max(0, presets.findData(selected)))
            load_button.setEnabled(presets.currentData() is not None)
        presets.currentIndexChanged.connect(lambda: load_button.setEnabled(presets.currentData() is not None))
        def draft_configuration():
            value = dict(staged[0])
            value.update(typography=(fonts.currentData(), sizes.currentData()) if fonts.currentData() and adaptable else None,
                         theme=themes.currentData(), margin=margins.currentData() if adaptable else 'medium',
                         alignment=alignments.currentData() if adaptable else 'original')
            return validate_configuration(value)
        def save_configuration():
            name, accepted = QInputDialog.getText(dialog, 'Salvar configuração',
                'Nome (até 80 caracteres; um nome existente será atualizado):', text=presets.currentData() or '')
            if not accepted:
                return
            try:
                self.library.save_preset(name, draft_configuration())
            except (ValueError, sqlite3.Error) as error:
                QMessageBox.warning(dialog, 'Não foi possível salvar',
                    safe_message(error, 'Verifique o nome e tente novamente.'))
                return
            refresh_presets(name.strip())
            preset_status.setText('Configuração salva. Em outro documento, escolha-a e clique em Carregar e Aplicar.')
        def load_configuration():
            try:
                value = self.library.preset(presets.currentData())
            except (ValueError, TypeError, sqlite3.Error) as error:
                QMessageBox.warning(dialog, 'Não foi possível carregar',
                    safe_message(error, 'Não foi possível carregar a configuração selecionada.'))
                return
            staged[0] = value
            family, size = value['typography'] or (None, 12)
            for combo, value_to_set in [(fonts, family), (sizes, size), (themes, value['theme']),
                                         (margins, value['margin']), (alignments, value['alignment'])]:
                combo.blockSignals(True)
                combo.setCurrentIndex(combo.findData(value_to_set))
                combo.blockSignals(False)
            update_preview()
            preset_status.setText('Configuração carregada. Clique em Aplicar para usá-la neste documento.' +
                                 ('' if adaptable else ' Serão aplicadas as opções compatíveis com a diagramação fixa.'))
        save_button.clicked.connect(save_configuration)
        load_button.clicked.connect(load_configuration)
        refresh_presets()
        buttons = QDialogButtonBox()
        apply = buttons.addButton('Aplicar', QDialogButtonBox.ButtonRole.AcceptRole)
        reset = buttons.addButton('Restaurar padrão', QDialogButtonBox.ButtonRole.ResetRole)
        buttons.addButton('Cancelar', QDialogButtonBox.ButtonRole.RejectRole)
        chosen = [None]
        def accept():
            chosen[0] = draft_configuration()
            dialog.accept()
        def reset_defaults():
            chosen[0] = self.reading_configuration()
            chosen[0].update(typography=None, theme='auto', margin='medium', alignment='original',
                             filter_mode='original', filter_strength=100)
            dialog.accept()
        apply.clicked.connect(accept)
        reset.clicked.connect(reset_defaults)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        self._appearance_dialog = dialog
        self._appearance_preview_update = update_preview
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.apply_configuration(chosen[0])
        finally:
            self._appearance_dialog = self._appearance_preview_update = None
            dialog.deleteLater()

    def reading_configuration(self):
        typography = self.book.typography if isinstance(self.book, EpubBook) else None
        theme, margin = self.library.appearance(self.current_path)
        return validate_configuration(dict(version=1, typography=typography, theme=theme, margin=margin,
            alignment=self.library.alignment(self.current_path), fit=bool(self.fit), width_fit=bool(self.width_fit),
            scale=float(self.scale), double_page=bool(self.double_page), continuous=bool(self.continuous),
            rtl=bool(self.rtl), cover_alone=bool(self.cover_alone),
            filter_mode=self.filter_mode, filter_strength=int(self.filter_strength)))

    def apply_configuration(self, configuration):
        if not isinstance(self.book, TEXT_BOOKS):
            return False
        try:
            value = validate_configuration(configuration)
        except ValueError as error:
            QMessageBox.warning(self, 'Configuração inválida',
                safe_message(error, 'Revise os valores da configuração.'))
            return False
        location = self.current_text_location() if isinstance(self.book, EpubBook) else None
        if not self.apply_appearance(value['typography'], value['theme'], value['margin'], value['alignment']):
            return False
        # All geometry settings are changed together, avoiding intermediate page jumps.
        self.progress_timer.stop()
        index, fraction = self.index, self.scroll_fraction
        boxes = {}
        if location:
            index = self.book.resolve_location(location) or 0
            boxes = self.book.anchor_boxes(location)
            fraction = boxes[index][0][1] / self.book.PAGE.height() if boxes.get(index) else 0.0
        vertical = self.scroll.verticalScrollBar().value()
        self.flow.detach()
        for key in ('fit', 'width_fit', 'scale', 'double_page', 'continuous', 'rtl', 'cover_alone'):
            setattr(self, key, value[key])
        self.width_before = None
        self.index, self.scroll_fraction = index, fraction
        self.filter_mode, self.filter_strength = value['filter_mode'], value['filter_strength']
        if self.continuous:
            self.stack.setCurrentWidget(self.flow)
            self.flow.attach(self.book, index, fraction, self.view_mode(), self.scale)
        else:
            self.stack.setCurrentWidget(self.scroll)
        self.sync_reading_actions()
        self.load_display()
        if not self.continuous:
            if isinstance(self.book, EpubBook):
                # Use the current page fraction after reflow, independent of zoom.
                if boxes.get(index):
                    self.reveal_pdf_rect(index, QRectF(*boxes[index][0]))
            else:
                self.scroll.verticalScrollBar().setValue(vertical)
        if not self.storage_write(lambda: self.library.save_visual(self.current_path, self.filter_mode, self.filter_strength)):
            return False
        self.save_progress()
        self.update_controls()
        self.statusBar().showMessage('Configuração de leitura aplicada e salva para este documento.', 5000)
        return True

    def current_text_location(self):
        fraction = self.scroll_fraction if self.continuous else 0.0
        if not self.continuous:
            for page, region in self.page_rectangles():
                if page == self.index and region.height() > 0:
                    fraction = max(0.0, min(0.999, (self.scroll.verticalScrollBar().value() - region.y()) / region.height()))
                    break
        return self.book.location(self.index, fraction)

    def apply_typography(self, typography):
        if isinstance(self.book, EpubBook):
            self.apply_appearance(typography, self.book.theme, self.book.margin)

    @measured
    def apply_appearance(self, typography, theme, margin, alignment=None):
        if not isinstance(self.book, TEXT_BOOKS):
            return
        if theme not in READING_THEMES or margin not in READING_MARGINS:
            return
        book, path = self.book, self.current_path
        adaptable = isinstance(book, EpubBook)
        alignment = (book.alignment if adaptable else 'original') if alignment is None else alignment
        if alignment not in READING_ALIGNMENTS:
            return False
        geometry_changed = adaptable and (typography != book.typography or margin != book.margin or alignment != book.alignment)
        if geometry_changed and isinstance(book, PdfReflowBook) and book.loading:
            self.statusBar().showMessage('Aguarde o fim do carregamento para repaginar.', 4000)
            return False
        if not geometry_changed:
            def save():
                with self.library.db:
                    self.library.save_appearance(path, theme, margin if adaptable else self.library.appearance(path)[1],
                        alignment if adaptable else self.library.alignment(path))
                    self.library.db.execute('INSERT OR REPLACE INTO image_preferences VALUES(?,?,?)', (path, 'original', 100))
            if not self.storage_write(save):
                return
            if adaptable:
                book.set_theme(theme)
            self.filter_mode, self.filter_strength = 'original', 100
            self.filter_actions['original'].setChecked(True)
            self.refresh_page_colors()
            self.statusBar().showMessage('Tema e cores do texto atualizados.', 4000)
            return True
        location = self.current_text_location()
        previous = book.typography, book.margin, book.alignment
        query = self.find_field.text()
        if query and 0 <= self.search_index < len(self.search_anchors):
            self._search_restore_anchor = self.search_anchors[self.search_index]
        self.progress_timer.stop()
        self.search_timer.stop()
        self.search_debounce.stop()
        self.flow.stop_animation()
        self.flow.loader.stop()
        self.selection_popup.hide()
        self.selection = self.selection_start = None
        self.dragging_text = False
        # Clear geometry immediately; no stale rectangles are displayed after reflow.
        self.search_hits, self.search_by_page, self.search_index = [], {}, -1
        self._reflowing = True
        self.stack.setUpdatesEnabled(False)
        progress = QProgressDialog('Atualizando a aparência…', 'Cancelar', 0, len(book.chapters)+1, self)
        progress.setWindowModality(Qt.WindowModality.ApplicationModal)
        progress.setMinimumDuration(200)
        def step(done, total):
            # Avoid processing a modal UI update for every single chapter.
            if done == 0 or done + 1 == total or time.monotonic() >= step.next_update:
                progress.setValue(done)
                step.next_update = time.monotonic() + 0.04
            if progress.wasCanceled():
                raise ReadingCancelled()
        step.next_update = 0.0
        try:
            self.library.capture_anchors(path, book)
            book.reflow(typography, step, margin, alignment)
            target = book.resolve_location(location) or 0
            with self.library.db:
                self.library.save_typography(path, typography)
                self.library.save_appearance(path, theme, margin, alignment)
                self.library.db.execute('INSERT OR REPLACE INTO image_preferences VALUES(?,?,?)', (path, 'original', 100))
                self.library.reflow_records(path, book)
                self.library.db.execute('UPDATE books SET page=? WHERE path=?', (target, path))
                self.library.db.execute('INSERT OR REPLACE INTO epub_locations VALUES(?,?)', (path, json.dumps(location)))
        except Exception as error:
            if (book.typography, book.margin, book.alignment) != previous:
                book.reflow(previous[0], margin=previous[1], alignment=previous[2])
            if not isinstance(error, ReadingCancelled):
                report_error('CMX-APPEARANCE-001', error)
                self.statusBar().showMessage('Não foi possível alterar a aparência (CMX-APPEARANCE-001).', 7000)
            if self.continuous:
                self.flow.loader.start(0)
            if query:
                self.start_pdf_search()
            return
        finally:
            progress.close()
            self._reflowing = False
            self.stack.setUpdatesEnabled(True)
        book.set_theme(theme)
        self.filter_mode, self.filter_strength = 'original', 100
        self.filter_actions['original'].setChecked(True)
        self.index = target
        boxes = book.anchor_boxes(location)
        rects = boxes.get(target, [])
        fraction = rects[0][1] / book.PAGE.height() if rects else 0.0
        self.scroll_fraction = fraction
        if self.continuous:
            self.flow.attach(book, target, fraction, self.view_mode(), self.scale)
        self.refresh_annotations()
        self.load_display()
        self.update_controls()
        if rects and not self.continuous:
            self.reveal_pdf_rect(target, QRectF(*rects[0]))
        self.refresh_library()
        if query:
            self._search_restore_page = target
            self.start_pdf_search()
        self.statusBar().showMessage('Aparência atualizada. A paginação foi recalculada.', 5000)
        return True

    def make_reader_sidebar(self):
        panel = QFrame()
        panel.setObjectName('readerSidebar')
        panel.setFixedWidth(320)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10,14,10,15)
        top = QHBoxLayout()
        back = QPushButton('×  Voltar à biblioteca')
        back.clicked.connect(self.show_home)
        top.addWidget(back)
        more = QToolButton()
        more.setText('Mais ⋯')
        more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(more)
        menu.addAction('Abrir arquivo…', self.choose_file)
        for menu_action in self.menuBar().actions():
            submenu = menu_action.menu()
            if submenu:
                menu.addMenu(submenu)
                for action in submenu.actions():
                    self.addAction(action)
        more.setMenu(menu)
        top.addWidget(more)
        layout.addLayout(top)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget {background:transparent;}')
        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(0,10,0,0)
        heading = QLabel('FERRAMENTAS DE LEITURA')
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body.addWidget(heading)
        grid = QGridLayout()
        grid.setSpacing(7)
        self.reader_buttons = {}
        self.reader_tiles = {}
        self.reader_tiles_grid = grid
        entries = [
            ('double','Página dupla',self.double_action),
            ('rtl','Mangá',self.rtl_action),
            ('continuous','Contínua',self.continuous_action),
            ('filters','Filtros',None),
            ('zoom','Zoom',None),
            ('save','Salvar página',self.export_action),
            ('bookmark','Marcar\npágina',self.bookmark),
            ('search','Procurar\npalavra',self.pdf_search),
            ('page','Procurar\npágina',self.jump)]
        for n,(key,title,action) in enumerate(entries):
            tile = QWidget()
            column = QVBoxLayout(tile)
            column.setContentsMargins(0,0,0,0)
            column.setSpacing(5)
            button = QToolButton()
            button.setFixedSize(72,72)
            button.setIconSize(QSize(52,52))
            if action:
                action.setIcon(reader_icon(key))
                button.setDefaultAction(action)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            button.setIcon(reader_icon(key))
            button.setAccessibleName(title.replace('\n',' '))
            button.setToolTip(title.replace('\n',' ') + (f' ({action.shortcut().toString()})' if action and not action.shortcut().isEmpty() else ''))
            if key=='filters':
                button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
                button.setMenu(self.filters_menu)
            elif key=='zoom':
                self.zoom_menu = QMenu('Zoom', self)
                self.zoom_presets = {}
                group = QActionGroup(self.zoom_menu)
                group.setExclusive(True)
                for percent in (30, 50, 65, 80, 100, 125, 150, 200):
                    preset = self.zoom_menu.addAction(f'{percent}%')
                    preset.setCheckable(True)
                    group.addAction(preset)
                    preset.triggered.connect(lambda checked=False, value=percent: self.set_zoom(value / 100))
                    self.zoom_presets[percent] = preset
                button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
                button.setMenu(self.zoom_menu)
                button.setToolTip('Zoom: escolha uma porcentagem. Ctrl + roda: cima aumenta; baixo diminui.')
            label = QLabel(title)
            label.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            label.setFixedHeight(34)
            column.addWidget(button,0,Qt.AlignmentFlag.AlignHCenter)
            column.addWidget(label)
            grid.addWidget(tile,n//3,n%3)
            self.reader_buttons[key] = button
            self.reader_tiles[key] = tile
        body.addLayout(grid)
        self.appearance_button = QToolButton()
        self.appearance_button.setText('Aa — Aparência')
        self.appearance_button.setToolTip('Fonte, tamanho, tema, margens e alinhamento')
        self.appearance_button.clicked.connect(self.show_appearance)

        self.pdf_mode_button=QToolButton()
        self.pdf_mode_button.setText('Ativar PDF adaptável')
        self.pdf_mode_button.clicked.connect(lambda:self.toggle_pdf_adaptive(not isinstance(self.book,PdfReflowBook)))
        self.pdf_mode_button.setToolTip('Alternar entre o texto adaptável e a diagramação original do PDF')

        self.pdf_mode_note=QLabel()
        self.pdf_mode_note.setWordWrap(True)
        body.addWidget(self.pdf_mode_note)
        self.ocr_button=QToolButton()
        self.ocr_button.setText('OCR — Reconhecer texto')
        self.ocr_button.clicked.connect(self.show_ocr_dialog)
        self.extra_reader_tiles = {}
        for col, (button, icon, caption) in enumerate([
            (self.pdf_mode_button,'double','PDF adaptável'),
            (self.appearance_button,'appearance','Aparência'),
            (self.ocr_button,'ocr','OCR · Reconhecer\ntexto')]):
            tile=QWidget();column=QVBoxLayout(tile);column.setContentsMargins(0,0,0,0)
            button.setFixedSize(76,72)
            button.setIcon(reader_icon(icon));button.setIconSize(QSize(48,48))
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            button.setAccessibleName(caption.replace('\n',' '))
            column.addWidget(button,0,Qt.AlignmentFlag.AlignHCenter)
            label=QLabel(caption);label.setAlignment(Qt.AlignmentFlag.AlignHCenter);label.setWordWrap(True)
            column.addWidget(label)
            grid.addWidget(tile,3,col)
            self.extra_reader_tiles[('adaptive', 'appearance', 'ocr')[col]] = tile
        # A short, always-visible bookmark navigator, separate from the full dock.
        self.sidebar_marks_label = QLabel('MARCADORES DESTE LIVRO')
        body.addWidget(self.sidebar_marks_label)
        self.sidebar_marks = QListWidget()
        self.sidebar_marks.setAccessibleName('Marcadores rápidos do livro atual')
        self.sidebar_marks.setMaximumHeight(225)
        self.sidebar_marks.setSpacing(5)
        self.sidebar_marks.itemDoubleClicked.connect(self.goto_bookmark)
        body.addWidget(self.sidebar_marks)
        body.addStretch()
        area.setWidget(content)
        layout.addWidget(area,1)
        self.page_position = QLabel('Página — / —')
        self.page_position.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dock = QFrame()
        dock.setObjectName('dock')
        self.reader_root.addWidget(dock)
        navigation = QHBoxLayout(dock)
        navigation.setContentsMargins(10, 6, 10, 6)

        def control(action, title, icon=None):
            button = QToolButton()
            button.clicked.connect(action.trigger)
            def sync_button():
                button.setEnabled(action.isEnabled())
            action.changed.connect(sync_button)
            sync_button()
            button.setToolTip(action.text())
            button.setAccessibleName(action.text())
            button.setFixedSize(36, 34)
            if icon:
                button.setIcon(reader_icon(icon))
                button.setIconSize(QSize(24, 24))
            else:
                button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
                button.setText(title)
            navigation.addWidget(button)

        home_button = QToolButton()
        home_button.setText('‹  Biblioteca')
        home_button.clicked.connect(self.show_home)
        navigation.addWidget(home_button)
        self.sidebar_toggle = QToolButton()
        self.sidebar_toggle.setText('☰')
        self.sidebar_toggle.setToolTip('Mostrar ou recolher ferramentas')
        self.sidebar_toggle.clicked.connect(self.toggle_reader_sidebar)
        navigation.addWidget(self.sidebar_toggle)
        control(self.previous, '', 'left')
        navigation.addWidget(self.page_position)
        control(self.next, '', 'right')
        self.page_slider = QSlider(Qt.Orientation.Horizontal)
        self.page_slider.setAccessibleName('Página do documento')
        self.page_slider.setTracking(False)
        self.page_slider.valueChanged.connect(self.seek_page)
        self.page_slider.sliderMoved.connect(lambda value: self.page_position.setText(
            f'Ir à página {value} / {len(self.book.pages)}' if self.book else 'Página — / —'))
        self.page_slider.sliderPressed.connect(self.flow.stop_animation)
        navigation.addWidget(self.page_slider, 1)
        control(self.zoom_out, '−')
        control(self.zoom_in, '+')
        control(self.fullscreen_action, '⛶')
        self.quick_rail = QFrame()
        self.quick_rail.setObjectName('rail')
        self.quick_buttons = {}
        rail = QVBoxLayout(self.quick_rail)
        rail.setContentsMargins(5, 10, 5, 10)
        rail.setSpacing(8)
        for key in ('double', 'continuous', 'bookmark', 'page', 'filters'):
            source = self.reader_buttons[key]
            shortcut = QToolButton()
            if source.defaultAction():
                shortcut.setDefaultAction(source.defaultAction())
            else:
                shortcut.setMenu(source.menu())
                shortcut.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            shortcut.setIcon(reader_icon(key))
            shortcut.setIconSize(QSize(23, 23))
            shortcut.setFixedSize(36, 36)
            shortcut.setToolTip(source.toolTip())
            shortcut.setAccessibleName(source.accessibleName())
            self.quick_buttons[key] = shortcut
            rail.addWidget(shortcut)
        rail.addStretch()
        self.reading_layout.insertWidget(0, self.quick_rail)
        self.reading_layout.insertWidget(0, panel)
        self.reader_sidebar = panel
        panel.hide()
        self._sync_rail()
        self.reading_bar.hide()

    def _sync_rail(self):
        compact = self.width() < 900 or self.height() < 470
        self.quick_rail.setVisible(self.reader_sidebar.isHidden() and not compact)
        self.stack.setContentsMargins(0, 0, 0 if self.quick_rail.isHidden() else 48, 0)

    def toggle_reader_sidebar(self):
        visible=not self.reader_sidebar.isVisible()
        self.reader_sidebar.setVisible(visible)
        self._sync_rail()
        if self.continuous:
            QTimer.singleShot(0, self.render)

    def schedule_reader_theme(self, *args):
        # O Qt atualiza a paleta após emitir colorSchemeChanged.
        QTimer.singleShot(0, self.apply_reader_theme)

    def refresh_page_colors(self):
        if not self.book:
            return
        if self.continuous:
            self.flow.cache.clear()
            self.flow.errors.clear()
            self.flow.loader.start(0)
            self.flow.viewport().update()
        else:
            vertical, horizontal = self.scroll.verticalScrollBar().value(), self.scroll.horizontalScrollBar().value()
            self.load_display()
            self.scroll.verticalScrollBar().setValue(vertical)
            self.scroll.horizontalScrollBar().setValue(horizontal)
        self.update_controls()

    def sync_reading_background(self):
        background = brand_colors()[0]
        foreground = '#f3f3f5'
        if isinstance(self.book, PdfReflowBook) and self.current_path:
            background, foreground, _ = reading_colors(self.library.appearance(self.current_path)[0])
        self.flow.canvas_background = background
        self.scroll.setStyleSheet(f'QScrollArea {{background:{background};border:0;}}')
        self.scroll.viewport().setStyleSheet(f'background:{background};')
        self.page.setStyleSheet(f'color:{foreground};background:{background};font-size:18px;')
        self.flow.viewport().update()

    def apply_reader_theme(self):
        if self.closed or getattr(self, '_reflowing', False):
            return
        palette = QApplication.palette()
        background = brand_colors()[0]
        foreground = '#f3f3f5'
        signature = background, foreground, brand_colors()[1]
        if getattr(self, '_reader_theme', None) != signature:
            self._reader_theme = signature
            self.setStyleSheet(interface_stylesheet())
            self.scroll.setStyleSheet(f'QScrollArea {{background:{background};border:0;}}')
            self.scroll.viewport().setStyleSheet(f'background:{background};')
            self.page.setStyleSheet(f'color:{foreground};background:{background};font-size:18px;')
            self.flow.viewport().update()
            dialog = getattr(self, '_appearance_dialog', None)
            if dialog:
                dialog.setStyleSheet(interface_stylesheet())
                self._appearance_preview_update()
        self.sync_reading_background()
        if isinstance(self.book, TEXT_BOOKS) and self.current_path:
            theme = self.library.appearance(self.current_path)[0]
            if theme == 'auto':
                colors = reading_colors(theme)
                if isinstance(self.book, EpubBook):
                    if self.book.set_theme(theme):
                        self.refresh_page_colors()
                elif getattr(self, '_fixed_page_colors', None) != colors:
                    self._fixed_page_colors = colors
                    self.refresh_page_colors()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and getattr(self, 'flow', None):
            self.flow.invalidate_requests()
            self.flow.loader.stop()
            if not self.isMinimized() and self.flow.book:
                self.flow.loader.start(0)
        if event.type() == QEvent.Type.WindowStateChange and isinstance(getattr(self, 'book', None), PdfReflowBook):
            self._sessions.pause(self.isMinimized())
            self.book.pause_loading(not self._sessions.runnable(self._active_token))
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange) and hasattr(self, 'reader_sidebar'):
            self.schedule_reader_theme()

    def seek_page(self, value):
        if not self.book:
            return
        index = max(0,min(len(self.book.pages)-1,value-1))
        if self.continuous:
            self.selection_popup.hide()
            self.selection = self.selection_start = None
            self.flow.jump(index,0,smooth=False)
            self.index, self.scroll_fraction = index, 0.0
            self.update_controls()
            self.save_progress()
        else:
            self.move(index-self.index)

    @measured
    def show_home(self):
        if hasattr(self, 'translation_dock'):
            self.translation_dock.hide()
        if not hasattr(self,'home'):
            return
        if self._opening:
            return
        self.save_progress()
        self._sessions.close()
        self.flow.detach()
        self.reset_pdf_state()
        if self.book:
            self.book.close()
        self.book = None
        self.current_path = None
        self._active_remote_document = None
        self.original = QPixmap()
        self.page.clear()
        self._remote_page_timer.stop()
        self.screens.setCurrentWidget(self.home)
        self.reading_bar.hide()
        self.menuBar().hide()
        self.dock.hide()
        self.annotations_dock.hide()
        self.setWindowTitle(f'Reader Comix {__version__} — Biblioteca')
        self.update_controls()
        self.home.rescan()
        self.home.poll.start()

    def make_translation_menu(self):
        """Optional PDF-only Ollama translation panel; no downloads or startup requests."""
        menu = self.menuBar().addMenu('Tradução IA')
        action = QAction('Abrir painel de tradução…', self)
        action.setShortcut('Ctrl+Alt+T')
        action.triggered.connect(self.show_translation_panel)
        menu.addAction(action)
        self.addAction(action)

    def show_translation_panel(self):
        if self.book is None:
            QMessageBox.information(self, 'Tradução', 'Abra um PDF com texto selecionável antes de traduzir.')
            return
        if not isinstance(self.book, PdfBook) or isinstance(self.book, FixedEpubBook):
            QMessageBox.information(self, 'Tradução', 'A tradução integrada está disponível somente para PDF com texto selecionável.')
            return
        if not hasattr(self, 'translation_dock'):
            from .ui.translation_panel import TranslationDock
            self.translation_dock = TranslationDock(self)
            self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.translation_dock)
        self.translation_dock.show()
        self.translation_dock.raise_()
        self.translation_dock.refresh_page()

    def make_pdf_menu(self):
        self.search_model = None
        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.timeout.connect(self.scan_search_page)
        self.search_debounce = QTimer(self)
        self.search_debounce.setSingleShot(True)
        self.search_debounce.setInterval(250)
        self.search_debounce.timeout.connect(self.start_pdf_search)
        menu = self.menuBar().addMenu('Texto')
        self.outline_action = QAction('Sumário…', self)
        self.outline_action.triggered.connect(self.show_outline)
        menu.addAction(self.outline_action)
        self.pdf_search_text = ''
        self.pdf_search = QAction('Localizar texto…', self)
        self.pdf_search.setShortcut('Ctrl+F')
        self.pdf_search.triggered.connect(self.search_pdf)
        menu.addAction(self.pdf_search)
        self.pdf_next_match = QAction('Próxima ocorrência', self)
        self.pdf_next_match.setShortcut('F3')
        self.pdf_next_match.triggered.connect(lambda: self.step_search(1))
        menu.addAction(self.pdf_next_match)
        self.pdf_previous_match = QAction('Ocorrência anterior', self)
        self.pdf_previous_match.setShortcut('Shift+F3')
        self.pdf_previous_match.triggered.connect(lambda: self.step_search(-1))
        menu.addAction(self.pdf_previous_match)
        menu.addSeparator()
        self.highlight_action = QAction('Destacar texto selecionado', self)
        self.highlight_action.setShortcut('Ctrl+H')
        self.highlight_action.triggered.connect(lambda checked=False: self.highlight_selection())
        menu.addAction(self.highlight_action)
        self.remove_highlight_action=QAction('Retirar destaque',self)
        self.remove_highlight_action.setShortcut('Ctrl+Shift+H')
        self.remove_highlight_action.triggered.connect(self.remove_selected_highlight)
        menu.addAction(self.remove_highlight_action)
        self.ocr_action=QAction('OCR e documentos difíceis…',self)
        self.ocr_action.triggered.connect(self.show_ocr_dialog)
        menu.addAction(self.ocr_action)
        self.pdf_adaptive_action=QAction('PDF adaptável',self)
        self.pdf_adaptive_action.setCheckable(True)
        self.pdf_adaptive_action.triggered.connect(self.toggle_pdf_adaptive)
        menu.addAction(self.pdf_adaptive_action)
        comment = QAction('Comentar seleção…', self)
        comment.setShortcut('Ctrl+Alt+M')
        comment.triggered.connect(self.comment_selection)
        menu.addAction(comment)
        copy = QAction('Copiar texto selecionado', self.stack)
        copy.setShortcut('Ctrl+C')
        copy.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        copy.triggered.connect(self.copy_selection)
        self.stack.addAction(copy)
        menu.addAction(copy)

        self.find_bar = QToolBar('Busca no livro', self)
        self.find_bar.setMovable(False)
        self.addToolBar(Qt.ToolBarArea.BottomToolBarArea, self.find_bar)
        self.find_field = QLineEdit()
        self.find_field.setPlaceholderText('Procurar no documento…')
        self.find_field.setMinimumWidth(240)
        self.find_field.textChanged.connect(self.queue_search)
        self.find_field.returnPressed.connect(self.search_enter)
        self.find_bar.addWidget(self.find_field)
        self.find_count = QLabel('Digite uma palavra ou expressão.  ')
        self.find_bar.addWidget(self.find_count)
        self.find_bar.addAction(self.pdf_previous_match)
        self.find_bar.addAction(self.pdf_next_match)
        self.find_bar.addAction('Resultados', self.show_search_results)
        self.select_match_action = self.find_bar.addAction('Selecionar resultado', self.select_search_hit)
        self.select_match_action.setEnabled(False)
        self.find_bar.addAction('Fechar', self.close_search)
        self.find_bar.hide()
        self.results_dock = QDockWidget('Resultados da busca', self)
        self.results_dock.setMinimumWidth(260)
        self.search_results = QListWidget()
        self.search_results.itemClicked.connect(self.choose_search_result)
        self.search_results.itemDoubleClicked.connect(lambda item: self.select_search_hit())
        self.results_dock.setWidget(self.search_results)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.results_dock)
        self.results_dock.hide()
        menu.addAction(self.results_dock.toggleViewAction())

    def show_search_results(self):
        self.results_dock.show()
        self.results_dock.raise_()

    def choose_search_result(self, item):
        number = item.data(Qt.ItemDataRole.UserRole)
        if 0 <= number < len(self.search_hits):
            self.search_index = number
            self.reveal_search_hit()

    def select_search_hit(self):
        if not 0 <= self.search_index < len(self.search_selections):
            return
        selected = self.search_selections[self.search_index]
        if selected is None or not selected.isValid():
            self.statusBar().showMessage('Não foi possível selecionar o texto desta ocorrência.', 4000)
            return
        self.reveal_search_hit()
        self.selection = (self.search_hits[self.search_index][0], selected)
        self.repaint_annotations()
        self.selection_popup.show_near(self.stack.mapToGlobal(self.stack.rect().center()))
        self.statusBar().showMessage('Ocorrência selecionada: destaque, copie, comente ou adicione um marcador.', 5000)


    def show_outline(self):
        entries = []
        if isinstance(self.book, EpubBook):
            entries = [(chapter['title'], self.book.offsets[i]) for i, chapter in enumerate(self.book.chapters)]
        elif isinstance(self.book, PdfBook):
            from PySide6.QtPdf import QPdfBookmarkModel
            model = QPdfBookmarkModel(self)
            model.setDocument(getattr(self.book,'native_document',self.book.document))
            def collect(parent, depth=0):
                for row in range(model.rowCount(parent)):
                    index = model.index(row, 0, parent)
                    title = model.data(index, QPdfBookmarkModel.Role.Title)
                    page = model.data(index, QPdfBookmarkModel.Role.Page)
                    if page is not None:
                        entries.append(('  ' * depth + str(title), int(page)))
                    collect(index, depth + 1)
            collect(QModelIndex())
            model.deleteLater()
        if not entries:
            self.statusBar().showMessage('Este documento não possui sumário disponível.', 5000)
            return
        labels = [f'{i+1}. {title} — página {page+1}' for i, (title, page) in enumerate(entries)]
        current = max((i for i, (_, page) in enumerate(entries) if page <= self.index), default=0)
        label, accepted = QInputDialog.getItem(self, 'Sumário', 'Ir para:', labels, current, False)
        if accepted:
            self.seek_page(entries[labels.index(label)][1]+1)

    def search_pdf(self):
        if isinstance(self.book, TEXT_BOOKS):
            self.find_bar.show()
            self.find_field.setFocus()
            self.find_field.selectAll()

    def search_enter(self):
        if self.search_debounce.isActive():
            self.start_pdf_search()
        else:
            self.step_search(-1 if QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier else 1)

    def queue_search(self):
        self._search_restore_anchor = self._search_restore_page = None
        self.search_timer.stop()
        self.search_hits = []
        self.search_selections, self.search_anchors = [], []
        if hasattr(self, 'search_results'):
            self.search_results.clear()
        self.search_by_page = {}
        self.search_index = -1
        self.find_count.setText('Buscando…  ' if self.find_field.text().strip() else 'Digite uma palavra.  ')
        self.repaint_annotations()
        self.update_search_controls()
        self.search_debounce.start()

    def close_search(self):
        self.search_timer.stop()
        self.search_debounce.stop()
        self.find_field.blockSignals(True)
        self.find_field.clear()
        self.find_field.blockSignals(False)
        self.pdf_search_text = ''
        self.search_hits = []
        self.search_selections, self.search_anchors = [], []
        if hasattr(self, 'search_results'):
            self.search_results.clear()
        self.search_by_page = {}
        self.search_index = -1
        if self.search_model is not None:
            self.search_model.setSearchString('')
        self.find_bar.hide()
        self.results_dock.hide()
        self._search_restore_anchor = self._search_restore_page = None
        self.update_search_controls()
        self.repaint_annotations()
        (self.flow if self.continuous else self.scroll).setFocus()

    def start_pdf_search(self):
        self.search_debounce.stop()
        self.search_timer.stop()
        self.search_hits = []
        self.search_selections, self.search_anchors = [], []
        if hasattr(self, 'search_results'):
            self.search_results.clear()
        self.search_by_page = {}
        self.search_index = -1
        self.pdf_search_text = self.find_field.text().strip()
        if not isinstance(self.book, TEXT_BOOKS):
            return
        if isinstance(self.book, PdfBook):
            if self.search_model is None:
                from PySide6.QtPdf import QPdfDocument, QPdfSearchModel
                self.empty_search_document = QPdfDocument(self)
                self.search_model = QPdfSearchModel(self)
            self.search_model.setDocument(getattr(self.book,'native_document',self.book.document))
            self.search_model.setSearchString(self.pdf_search_text)
        self.search_page = 0
        if self.pdf_search_text:
            self.find_count.setText('Buscando…  ')
            self.search_timer.start(0)
        else:
            self.find_count.setText('Digite uma palavra ou expressão.  ')
        self.update_search_controls()
        self.repaint_annotations()

    def scan_search_page(self):
        if self.closed or not isinstance(self.book, TEXT_BOOKS) or not self.pdf_search_text:
            return
        page = self.search_page
        # Uma página por evento: permite cancelar ou trocar de documento durante a busca.
        ocr_page=getattr(self.book,'ocr_pages',{}).get(page)
        hits = (self.book.search_page(page, self.pdf_search_text) if isinstance(self.book, EpubBook)
                else ocr_page.search(self.pdf_search_text) if ocr_page else self.search_model.resultsOnPage(page))
        self.search_by_page.setdefault(page, [])
        for hit in hits:
            number = len(self.search_hits)
            rectangles = merge_text_rectangles(hit.rectangles())
            self.search_hits.append((page, rectangles))
            anchor = None
            if isinstance(self.book, EpubBook):
                selected = hit
                anchor = self.book.range_anchor(hit.chapter,hit.start,hit.end)
                snippet = self.book.range_text(hit.chapter,max(0,hit.start-45),hit.end+75)
            else:
                # Preserve PDFium's directed corners for rotated text; normalized
                # rectangles are used only for painting, never to infer reading direction.
                directed=hit.rectangles()
                selected = hit if ocr_page else (self.book.document.getSelection(page,
                    directed[0].topLeft(),directed[-1].bottomRight()) if directed else None)
                snippet = selected.text() if selected and selected.isValid() else self.pdf_search_text
            self.search_selections.append(selected)
            self.search_anchors.append(anchor)
            item = QListWidgetItem(f'{number+1} · Página {page+1}\n'+' '.join(snippet.split())[:160])
            item.setData(Qt.ItemDataRole.UserRole,number)
            self.search_results.addItem(item)
            for match_page, boxes in getattr(hit, 'page_rectangles', {page: rectangles}).items():
                self.search_by_page.setdefault(match_page, []).append((number, boxes))
        self.search_page += 1
        if self.search_page < len(self.book.pages):
            self.find_count.setText(f'Buscando… {len(self.search_hits)} ocorrências  ')
            self.search_timer.start(0)
        elif isinstance(self.book, PdfReflowBook) and self.book.loading:
            self.find_count.setText(f'Buscando… {len(self.search_hits)} ocorrências  ')
        elif self.search_hits:
            restore = getattr(self, '_search_restore_page', None)
            self._search_restore_page = None
            self.search_index = (next((i for i, hit in enumerate(self.search_hits) if hit[0] >= restore), 0)
                                 if restore is not None else 0)
            wanted = getattr(self, '_search_restore_anchor', None)
            self._search_restore_anchor = None
            if wanted:
                self.search_index = next((i for i,a in enumerate(self.search_anchors) if a and
                    all(a.get(k)==wanted.get(k) for k in ('href','position','end'))),self.search_index)
            self.search_results.setCurrentRow(self.search_index)
            if restore is None:
                self.reveal_search_hit()
            else:
                self.find_count.setText(f'{self.search_index + 1} de {len(self.search_hits)} ocorrências  ')
        else:
            self.find_count.setText('Nenhuma ocorrência encontrada.  ')
        self.update_search_controls()
        self.repaint_annotations()

    def update_search_controls(self):
        enabled = bool(self.search_hits) and not self.search_timer.isActive()
        self.pdf_next_match.setEnabled(enabled)
        self.pdf_previous_match.setEnabled(enabled)
        if hasattr(self, 'select_match_action'):
            self.select_match_action.setEnabled(enabled and 0 <= self.search_index < len(self.search_selections))

    def step_search(self, direction):
        if self.search_hits and not self.search_timer.isActive():
            self.search_index = (self.search_index + direction) % len(self.search_hits)
            self.reveal_search_hit()

    def reveal_search_hit(self):
        if not self.search_hits or self.search_index < 0:
            return
        page, rectangles = self.search_hits[self.search_index]
        self.search_results.setCurrentRow(self.search_index)
        self.find_count.setText(f'{self.search_index + 1} de {len(self.search_hits)} · página {page + 1}  ')
        if not rectangles:
            return
        if self.continuous:
            self.reveal_pdf_rect(page, rectangles[0])
        else:
            if page not in self.display_indices:
                self.move(page - self.index)
            self.reveal_pdf_rect(page, rectangles[0])
        self.repaint_annotations()

    def reveal_pdf_rect(self, page, rect):
        size = self.book.document.pagePointSize(page)
        if self.continuous:
            factor = self.flow.heights[page] / size.height()
            target = self.flow.tops[page] + rect.center().y() * factor - self.flow.viewport().height() / 2
            self.flow.scroll_to(target)
            x = max(8, (self.flow.viewport().width() - self.flow.widths[page]) / 2)
            self.flow.horizontalScrollBar().setValue(round(x + rect.center().x() *
                self.flow.widths[page] / size.width() - self.flow.viewport().width() / 2))
        else:
            for index, region in self.page_rectangles():
                if index == page:
                    x = region.x() + rect.center().x() * region.width() / size.width()
                    y = region.y() + rect.center().y() * region.height() / size.height()
                    # Após o reset de posição e o recálculo das barras pelo Qt.
                    QTimer.singleShot(0, lambda x=x, y=y: self.scroll.ensureVisible(round(x), round(y), 60, 60)
                                      if not self.closed else None)

    def page_rectangles(self):
        if self.original.isNull():
            return []
        sx, sy = self.page.width() / self.original.width(), self.page.height() / self.original.height()
        return [(index, QRectF(rect.x()*sx, rect.y()*sy, rect.width()*sx, rect.height()*sy))
                for index, rect in self.page_regions]

    def repaint_annotations(self):
        self.page.update()
        self.flow.viewport().update()

    def paint_annotations(self, painter, index, rect):
        if not isinstance(self.book, TEXT_BOOKS):
            return
        size = self.book.document.pagePointSize(index)
        painter.save()
        painter.setClipRect(rect)
        painter.translate(rect.topLeft())
        painter.scale(rect.width()/size.width(), rect.height()/size.height())
        painter.setPen(Qt.PenStyle.NoPen)
        for row in self.annotation_rows:
            boxes = row.get('page_boxes', {row['page']: json.loads(row['rectangles'])}).get(index, [])
            if boxes:
                color = QColor(row['color'])
                if not color.isValid():
                    color = QColor('#ffd328')
                color.setAlpha(88 if row['kind'] == 'highlight' else 50)
                painter.setBrush(color)
                painter.setPen(QPen(QColor(row['color']), 0.7, Qt.PenStyle.DashLine)
                               if row['comment'] else Qt.PenStyle.NoPen)
                for coords in boxes:
                    painter.drawRect(QRectF(*coords))
        for number, rectangles in self.search_by_page.get(index, []):
            active = number == self.search_index
            painter.setBrush(QColor(25, 110, 255, 115 if active else 60))
            painter.setPen(QPen(QColor('#1261c9'), 1) if active else Qt.PenStyle.NoPen)
            for bounds in rectangles:
                painter.drawRect(bounds.adjusted(-1, -1, 1, 1))
        if self.selection:
            selected_boxes = getattr(self.selection[1], 'page_rectangles',
                {self.selection[0]: [polygon.boundingRect() for polygon in self.selection[1].bounds()]}).get(index, [])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(40, 130, 230, 95))
            for bounds in selected_boxes:
                painter.drawRect(bounds)
        painter.restore()

    def hit_pdf_page(self, watched, point, page_only=None):
        if not isinstance(self.book, TEXT_BOOKS):
            return None
        if self.continuous:
            regions = [(i, QRectF(max(8, (self.flow.viewport().width()-self.flow.widths[i])/2)
                        - self.flow.horizontalScrollBar().value(),
                        self.flow.tops[i]-self.flow.verticalScrollBar().value(),
                        self.flow.widths[i], self.flow.heights[i])) for i in self.flow.visible_indices()]
        else:
            if watched is self.scroll.viewport():
                point = QPointF(self.page.mapFrom(self.scroll.viewport(), point.toPoint()))
            regions = self.page_rectangles()
        for index, region in regions:
            if (page_only is None and region.contains(point)) or index == page_only:
                size = self.book.document.pagePointSize(index)
                x = max(0, min(size.width(), (point.x()-region.x())*size.width()/region.width()))
                y = max(0, min(size.height(), (point.y()-region.y())*size.height()/region.height()))
                return index, QPointF(x, y)
        return None

    def text_mouse_event(self, watched, event):
        if not isinstance(self.book, TEXT_BOOKS):
            return False
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            self.selection_popup.hide()
            self.selection = None
            self.selection_start = self.hit_pdf_page(watched, event.position())
            self.dragging_text = self.selection_start is not None
            self.flow.stop_animation()
            self.repaint_annotations()
            return self.dragging_text
        if kind in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease) and self.dragging_text:
            start_page, start = self.selection_start
            hit = self.hit_pdf_page(watched, event.position(), start_page)
            if hit:
                selected = self.book.document.getSelection(start_page, start, hit[1])
                self.selection = (start_page, selected) if selected.isValid() and selected.text() else None
            self.repaint_annotations()
            if kind == QEvent.Type.MouseButtonRelease:
                self.dragging_text = False
                if self.selection:
                    self.selection_popup.show_near(event.globalPosition().toPoint())
                    self.statusBar().showMessage('Seleção: marcador, destaque, cópia ou comentário.', 5000)
                else:
                    target = self.book.link_at(start_page, hit[1]) if hit and isinstance(self.book, EpubBook) else None
                    if target is not None:
                        self.move(target - self.index)
                    else:
                        self.statusBar().showMessage('Arraste sobre as letras para selecionar um trecho.', 5000)
            return True
        if kind == QEvent.Type.ContextMenu:
            hit = self.hit_pdf_page(watched, QPointF(event.pos()))
            menu = QMenu(self)
            if self.selection:
                menu.addAction('Adicionar marcador…', self.bookmark_selection)
                palette = menu.addMenu('Destacar seleção')
                for name, color in HIGHLIGHT_COLORS.items():
                    palette.addAction(name, lambda checked=False, c=color: self.highlight_selection(c))
                menu.addAction('Retirar destaque (Ctrl+Shift+H)', self.remove_selected_highlight)
                menu.addAction('Copiar seleção', self.copy_selection)
                menu.addAction('Adicionar comentário…', self.comment_selection)
            if hit:
                for row in self.annotation_rows:
                    boxes = row.get('page_boxes', {row['page']: json.loads(row['rectangles'])}).get(hit[0], [])
                    if any(QRectF(*r).contains(hit[1]) for r in boxes):
                        menu.addAction('Ler / editar comentário…', lambda checked=False, key=row['id']: self.edit_comment(key))
                        menu.addAction('Mudar cor…', lambda checked=False, key=row['id']: self.change_annotation_color(key))
                        menu.addAction('Remover anotação: ' + row['text'][:35],
                                       lambda checked=False, key=row['id']: self.delete_highlight(key))
            if not menu.isEmpty():
                menu.exec(event.globalPos())
            return True
        return False

    def copy_selection(self):
        if self.selection:
            self.selection_popup.dismiss()
            QApplication.clipboard().setText(self.selection[1].text())
            self.statusBar().showMessage('Texto copiado.', 3000)

    def selected_fragment(self):
        if not self.selection or not isinstance(self.book, TEXT_BOOKS):
            self.statusBar().showMessage('Selecione um trecho arrastando o mouse sobre o texto.', 5000)
            return None
        page, selected = self.selection
        rectangles = [[r.x(), r.y(), r.width(), r.height()]
                      for r in (polygon.boundingRect() for polygon in selected.bounds())]
        if isinstance(self.book,PdfReflowBook):
            anchor=self.selected_anchor()
            rectangles=self.book.source_rectangles(anchor)
            page=selected.chapter
            if not rectangles:
                self.statusBar().showMessage('Não foi possível associar a seleção à página original.',5000)
                return None
        return page, selected.text(), rectangles

    def selected_anchor(self):
        if self.selection and isinstance(self.book, EpubBook):
            selected = self.selection[1]
            return self.book.range_anchor(selected.chapter, selected.start, selected.end)
        return None

    def capture_new_anchors(self):
        if isinstance(self.book, EpubBook):
            self.library.capture_anchors(self.current_path, self.book)

    def highlight_selection(self, color=None):
        fragment = self.selected_fragment()
        if fragment is None:
            return
        self.selection_popup.dismiss()
        if not isinstance(color, str) or not QColor(color).isValid():
            color = QSettings('CMX', 'CMX').value('highlight_color', '#ffd328', str)
        if not QColor(color).isValid():
            color = '#ffd328'
        color = QColor(color).name()
        anchor = self.selected_anchor()
        existing = same_highlight(fragment, anchor, self.library.highlights(self.current_path))
        if existing:
            def undo_highlight():
                if existing['comment']:
                    with self.library.db:
                        self.library.db.execute("UPDATE highlights SET kind='comment',color='#65b4ff' WHERE id=? AND path=?",
                                                (existing['id'],self.current_path))
                else:
                    self.library.remove_highlight(existing['id'])
            if self.storage_write(undo_highlight):
                self.selection = None
                self.refresh_annotations()
                self.statusBar().showMessage('Destaque retirado da seleção.', 4000)
            return
        if self.storage_write(lambda: self.library.add_highlight(self.current_path, *fragment, color=color, anchor=anchor)):
            self.storage_write(self.capture_new_anchors)
            QSettings('CMX', 'CMX').setValue('highlight_color', color)
            self.selection = None
            self.refresh_annotations()
            self.statusBar().showMessage('Trecho salvo em Marcadores deste livro.', 5000)

    def choose_selection_color(self):
        if not self.selection:
            return
        color = QColorDialog.getColor(QColor('#ffd328'), self, 'Cor do destaque')
        if color.isValid():
            self.highlight_selection(color.name())

    def bookmark_selection(self):
        fragment = self.selected_fragment()
        if fragment is None:
            return
        self.selection_popup.dismiss()
        page, text, rectangles = fragment
        existing = same_highlight(fragment, self.selected_anchor(), self.library.highlights(self.current_path))
        if existing:
            return self.rename_bookmark_by_id(-existing['id'])
        suggested = ' '.join(text.split())[:80]
        name, ok = QInputDialog.getText(self, 'Adicionar marcador',
            f'Nome do marcador da página {page+1}:', text=suggested)
        if ok:
            if self.storage_write(lambda: self.library.set_text_mark(
                    self.current_path, page, name.strip() or suggested, text, rectangles, anchor=self.selected_anchor())):
                self.refresh_marks()
                self.storage_write(self.capture_new_anchors)
                self.statusBar().showMessage('Marcador salvo com a posição do trecho selecionado.', 5000)

    def comment_selection(self):
        fragment = self.selected_fragment()
        if fragment is None:
            return
        self.selection_popup.dismiss()
        comment, ok = QInputDialog.getMultiLineText(self, 'Adicionar comentário',
            'Comentário sobre: “' + fragment[1][:140] + '”')
        if ok and comment.strip():
            if self.storage_write(lambda: self.library.add_highlight(
                    self.current_path, *fragment, color='#65b4ff', comment=comment.strip(), kind='comment', anchor=self.selected_anchor())):
                self.storage_write(self.capture_new_anchors)
                self.selection = None
                self.refresh_annotations()
                self.annotations_dock.show()
                self.statusBar().showMessage('Comentário salvo junto ao trecho selecionado.', 5000)

    def make_annotations_panel(self):
        self.annotations_dock = QDockWidget('Anotações', self)
        self.annotations_dock.setMinimumWidth(230)
        panel = QWidget()
        layout = QVBoxLayout(panel)
        help_text = QLabel('Destaques e comentários do livro atual.\nDuplo clique para ir ao trecho.')
        help_text.setWordWrap(True)
        layout.addWidget(help_text)
        self.annotation_filter = QLineEdit()
        self.annotation_filter.setPlaceholderText('Buscar no trecho ou comentário…')
        self.annotation_type = QComboBox()
        for label,key in [('Todas as anotações','all'),('Destaques','highlight'),('Comentários','comment')]:
            self.annotation_type.addItem(label,key)
        self.annotation_count = QLabel()
        layout.addWidget(self.annotation_filter)
        layout.addWidget(self.annotation_type)
        layout.addWidget(self.annotation_count)
        self.annotation_filter.textChanged.connect(self.populate_annotations)
        self.annotation_type.currentIndexChanged.connect(self.populate_annotations)
        self.annotations_list = QListWidget()
        self.annotations_list.itemDoubleClicked.connect(lambda item: self.goto_annotation(item.data(Qt.ItemDataRole.UserRole)))
        layout.addWidget(self.annotations_list)
        for title, callback in [('Ir ao trecho', self.goto_selected_annotation),
                                ('Ler / editar comentário', self.edit_selected_comment),
                                ('Mudar cor', self.change_selected_color),
                                ('Copiar trecho e comentário', self.copy_annotation),
                                ('Excluir anotação', self.delete_selected_annotation)]:
            button = QPushButton(title)
            button.clicked.connect(lambda checked=False, fn=callback: fn())
            layout.addWidget(button)
        self.annotations_dock.setWidget(panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.annotations_dock)
        first_action = self.menuBar().actions()[0]
        first_action.menu().addAction(self.annotations_dock.toggleViewAction())
        self.annotations_dock.hide()
        self.annotations_dock.visibilityChanged.connect(
            lambda: QTimer.singleShot(0, self.render) if self.continuous else None)

    def refresh_annotations(self):
        self.annotation_rows = [dict(r) for r in self.library.highlights(self.current_path)] if self.current_path else []
        if isinstance(self.book,PdfReflowBook):
            self.annotation_rows=[self.book.project_record(r,'text') for r in self.annotation_rows]
        elif isinstance(self.book, EpubBook):
            for row in self.annotation_rows:
                if row.get('anchor'):
                    anchor = json.loads(row['anchor'])
                    row['page_boxes'] = self.book.anchor_boxes(anchor) if anchor else {}

        self.populate_annotations()
        self.refresh_marks()
        self.repaint_annotations()

    def remove_highlight_by_id(self, highlight_id):
        # Remove any old or new highlight with a single direct action.
        if not self.current_path:
            return
        if self.storage_write(lambda: self.library.clear_highlight(self.current_path,highlight_id)):
            self.selection = self.selection_start = None
            self.refresh_annotations()
            self.statusBar().showMessage('Destaque retirado. Comentários foram preservados.', 4000)

    def populate_annotations(self, *args):
        selected = self.selected_annotation_id()
        query = self.annotation_filter.text().strip().casefold()
        kind = self.annotation_type.currentData()
        self.annotations_list.clear()
        for row in self.annotation_rows:
            if query and query not in (row['text']+' '+row['comment']).casefold():
                continue
            if kind == 'highlight' and row['kind'] != 'highlight':
                continue
            if kind == 'comment' and not (row['comment'] or row['kind']=='comment'):
                continue
            text = ' '.join(row['text'].split())
            label = (f"Página {row['page']+1} · " if row['page'] >= 0 else 'Posição não localizada · ') + ('Comentário' if row['comment'] else 'Destaque')
            label += '\n' + text[:85]
            if row['comment']:
                label += '\n' + ' '.join(row['comment'].split())[:100]
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, row['id'])
            item.setToolTip(row['text'] + ('\n\n' + row['comment'] if row['comment'] else ''))
            swatch = QPixmap(12,12)
            swatch.fill(QColor(row['color']))
            item.setIcon(QIcon(swatch))
            self.annotations_list.addItem(item)
            if row['id'] == selected:
                self.annotations_list.setCurrentItem(item)
        self.annotation_count.setText(f'{self.annotations_list.count()} de {len(self.annotation_rows)} anotações')

    def copy_annotation(self):
        row = self.annotation(self.selected_annotation_id())
        if row:
            QApplication.clipboard().setText(row['text'] + ('\n\nComentário: '+row['comment'] if row['comment'] else ''))
            self.statusBar().showMessage('Trecho e comentário copiados.',3000)

    def selected_annotation_id(self):
        item = self.annotations_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def annotation(self, key):
        return next((r for r in self.annotation_rows if r['id'] == key), None)

    def goto_selected_annotation(self):
        self.goto_annotation(self.selected_annotation_id())

    def goto_annotation(self, key):
        row = self.annotation(key)
        if row is not None and row['page'] < 0:
            self.statusBar().showMessage('Trecho não localizado. A anotação permanece salva e pode ser copiada ou editada.',6000)
            return
        if row is not None and row['page'] >= 0:
            rectangles = json.loads(row['rectangles'])
            if not self.continuous:
                self.move(row['page']-self.index)
            if rectangles:
                self.reveal_pdf_rect(row['page'], QRectF(*rectangles[0]))
            (self.flow if self.continuous else self.scroll).setFocus()

    def edit_selected_comment(self):
        self.edit_comment(self.selected_annotation_id())

    def edit_comment(self, key):
        row = self.annotation(key)
        if row is None:
            return
        text, ok = QInputDialog.getMultiLineText(self, 'Ler / editar comentário',
            'Trecho: “' + row['text'][:180] + '”', text=row['comment'])
        if ok and self.storage_write(lambda: self.library.update_annotation(key, comment=text.strip())):
            self.refresh_annotations()

    def change_selected_color(self):
        self.change_annotation_color(self.selected_annotation_id())

    def change_annotation_color(self, key):
        row = self.annotation(key)
        if row is None:
            return
        color = QColorDialog.getColor(QColor(row['color']), self, 'Cor da anotação')
        if color.isValid() and self.storage_write(lambda: self.library.update_annotation(key, color=color.name())):
            self.refresh_annotations()

    def delete_selected_annotation(self):
        key = self.selected_annotation_id()
        if key is not None:
            self.delete_highlight(key)

    def delete_highlight(self, key):
        if self.storage_write(lambda: self.library.remove_highlight(key)):
            self.refresh_annotations()

    def goto_bookmark(self, item):
        mark_id = item.data(Qt.ItemDataRole.UserRole + 1)
        if mark_id is not None and mark_id < 0:
            return self.goto_annotation(-mark_id)
        page = item.data(Qt.ItemDataRole.UserRole)
        if page < 0:
            self.statusBar().showMessage('Este trecho não foi localizado no documento atual; o marcador permanece salvo.',6000)
            return
        row = next((r for r in self.display_marks() if r['id'] == item.data(Qt.ItemDataRole.UserRole + 1)), None)
        if isinstance(self.book, TEXT_BOOKS) and row and json.loads(row['rectangles']):
            if not self.continuous:
                self.move(page-self.index)
            self.reveal_pdf_rect(page, QRectF(*json.loads(row['rectangles'])[0]))
        else:
            self.move(page-self.index)

    def make_image_menu(self):
        menu = self.menuBar().addMenu('Filtros')
        self.filters_menu = menu
        self.filter_group = QActionGroup(self)
        self.filter_actions = {}
        for mode, title in FILTERS.items():
            action = QAction(title, self)
            action.setCheckable(True)
            action.setChecked(mode == self.filter_mode)
            action.triggered.connect(lambda checked=False, selected=mode: self.set_filter(selected))
            self.filter_group.addAction(action)
            menu.addAction(action)
            self.filter_actions[mode] = action
        self.filter_actions['original'].setShortcut('Ctrl+Shift+0')
        menu.addSeparator()
        self.strength_action = QWidgetAction(menu)
        self.strength_panel = QWidget(menu)
        strength_layout = QVBoxLayout(self.strength_panel)
        strength_layout.setContentsMargins(12, 7, 12, 8)
        self.strength_label = QLabel('Intensidade: 100%')
        self.strength_slider = QSlider(Qt.Orientation.Horizontal)
        self.strength_slider.setRange(1, 100)
        self.strength_slider.setValue(max(1, min(100, self.filter_strength)))
        self.strength_slider.setAccessibleName('Intensidade do filtro de 1 a 100 por cento')
        self.strength_slider.setMinimumWidth(200)
        strength_layout.addWidget(self.strength_label)
        strength_layout.addWidget(self.strength_slider)
        self.strength_action.setDefaultWidget(self.strength_panel)
        self.strength_timer = QTimer(self)
        self.strength_timer.setSingleShot(True)
        self.strength_timer.setInterval(130)
        self.strength_timer.timeout.connect(self.apply_filter_slider)
        self.strength_slider.valueChanged.connect(self.schedule_filter_slider)
        self.strength_slider.sliderReleased.connect(self.apply_filter_slider)
        menu.addAction(self.strength_action)

    def transform_page(self, pixmap, page_index=None):
        if isinstance(self.book, PdfBook) and self.current_path:
            if getattr(self, '_active_remote_document', None) is not None:
                # Selective dark-paper processing requires the PDF's original
                # resource rectangles and must not parse an identity marker.
                # Use neutral-tone rendering only; keep full fidelity in Original.
                if self.filter_mode == 'dark':
                    return pixmap
                return filter_pixmap(pixmap, self.filter_mode, self.filter_strength)
            # PDF requires a selective dark-paper filter. A blanket inversion
            # would recolour pictures and, combined with a dark page theme,
            # could invert the page twice. Retain the current page's OCR boxes.
            if self.filter_mode == 'dark' and not isinstance(self.book, FixedEpubBook):
                target = self.index if page_index is None else page_index
                ocr_record = getattr(self.book, 'ocr_records', {}).get(target)
                adjusted = darken_pdf_pixmap(pixmap, self.current_path, target, ocr_record)
                if self.filter_strength >= 100:
                    return adjusted
                # Qt composition avoids a second full-resolution PIL pass.
                blended = QPixmap(pixmap.size())
                blended.fill(Qt.GlobalColor.transparent)
                painter = QPainter(blended)
                painter.drawPixmap(0, 0, pixmap)
                painter.setOpacity(max(0, self.filter_strength) / 100)
                painter.drawPixmap(0, 0, adjusted)
                painter.end()
                return blended
            theme = self.library.appearance(self.current_path)[0]
            effective = ('black' if system_is_dark() else 'white') if theme == 'auto' else theme
            if effective == 'sepia':
                pixmap = filter_pixmap(pixmap, 'sepia', 100)
            elif theme == 'black' and not isinstance(self.book, FixedEpubBook):
                # Fixed-layout PDF pixels are not separable from its background.
                # Change neutral paper/ink while guarding embedded image areas.
                target = self.index if page_index is None else page_index
                # After local OCR a scanned page can be treated as paper,
                # instead of protecting the whole raster as an illustration.
                ocr_record = getattr(self.book, 'ocr_records', {}).get(target)
                pixmap = darken_pdf_pixmap(pixmap, self.current_path, target, ocr_record)
        return filter_pixmap(pixmap, self.filter_mode, self.filter_strength)

    def set_filter(self, mode, strength=None):
        self.selection_popup.hide()
        if (getattr(self, '_active_remote_document', None) is not None
                and isinstance(self.book, PdfBook) and mode == 'dark'):
            QMessageBox.information(self, 'Filtro de papel remoto',
                'A proteção de fotografias do Fundo escuro depende da análise completa '
                'das imagens do PDF. Para esse filtro, escolha Baixar para leitura offline.')
            return
        if isinstance(self.book, TEXT_BOOKS) and mode in ('original', 'dark', 'sepia'):
            self.apply_appearance(self.book.typography if isinstance(self.book, EpubBook) else None,
                                  {'original': 'white', 'dark': 'black', 'sepia': 'sepia'}[mode],
                                  self.book.margin if isinstance(self.book, EpubBook) else 'medium')
            return
        if mode != 'original':
            try:
                import PIL
            except ImportError:
                self.filter_actions[self.filter_mode].setChecked(True)
                QMessageBox.warning(self, 'Instale o Pillow',
                    'Para usar os filtros, execute no terminal do CMX:\n\n'
                    '.\\.venv\\Scripts\\python.exe -m pip install Pillow==12.3.0')
                return
        self.filter_mode = mode
        if strength is not None:
            self.filter_strength = max(1, min(100, strength))
        self.filter_actions[mode].setChecked(True)
        self.sync_filter_slider()
        if self.book:
            if self.continuous:
                self.flow.cache.clear()
                self.flow.errors.clear()
                self.flow.loader.start(0)
                self.flow.viewport().update()
            else:
                self.load_display()
            self.storage_write(lambda: self.library.save_visual(
                self.current_path, self.filter_mode, self.filter_strength))
        self.update_controls()

    def schedule_filter_slider(self, value):
        self.strength_label.setText(f'Intensidade: {value}%')
        self.strength_timer.start()

    def apply_filter_slider(self):
        self.strength_timer.stop()
        strength = self.strength_slider.value()
        if strength != self.filter_strength:
            self.set_filter(self.filter_mode, strength)

    def sync_filter_slider(self):
        self.strength_slider.blockSignals(True)
        self.strength_slider.setValue(max(1, min(100, self.filter_strength)))
        self.strength_slider.blockSignals(False)
        self.strength_label.setText(f'Intensidade: {self.strength_slider.value()}%')

    def update_reading_tool_visibility(self):
        """Compact sidebar layouts; update only when the document type changes."""
        text_book = isinstance(self.book, TEXT_BOOKS)
        if getattr(self, '_visible_tool_format', None) == text_book:
            return
        self._visible_tool_format = text_book
        grid = self.reader_tiles_grid
        for tile in (*self.reader_tiles.values(), *self.extra_reader_tiles.values()):
            grid.removeWidget(tile)
            tile.hide()
        visible = visible_reader_tiles(text_book)
        for key, button in self.quick_buttons.items():
            button.setVisible(key in visible)
        for position, key in enumerate(visible):
            tile = self.reader_tiles[key]
            grid.addWidget(tile, position // 3, position % 3)
            tile.show()
        if text_book:
            last_row = (len(visible) + 2) // 3
            for col, tile in enumerate(self.extra_reader_tiles.values()):
                grid.addWidget(tile, last_row, col)
                tile.show()
        for mode, action in self.filter_actions.items():
            action.setVisible(mode in visible_filter_modes(text_book))

    def make_wasd_shortcuts(self):
        # Limitadas ao leitor: não capturam letras na busca ou nos diálogos.
        for key, callback in [('W', lambda: self.vertical_key(-1)),
                              ('S', lambda: self.vertical_key(1)),
                              ('A', lambda: self.navigate(1 if self.rtl else -1)),
                              ('D', lambda: self.navigate(-1 if self.rtl else 1))]:
            action = QAction(self.stack)
            action.setShortcut(key)
            action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            action.triggered.connect(lambda checked=False, fn=callback: fn())
            self.stack.addAction(action)
        tools_menu = self.menuBar().addMenu('Ferramentas')
        locate = QAction('Localizar 7-Zip…', self)
        locate.triggered.connect(self.locate_sevenzip)
        tools_menu.addAction(locate)
        help_action = QAction('Atalhos de navegação', self)
        help_action.triggered.connect(self.show_navigation_help)
        tools_menu.addAction(help_action)
        self.wheel_action = QAction('Roda troca páginas no modo paginado', self)
        self.wheel_action.setCheckable(True)
        self.wheel_action.setChecked(True)
        self.wheel_action.toggled.connect(self.set_wheel_navigation)
        tools_menu.addAction(self.wheel_action)
        self.wheel_zoom_action = QAction('Shift + roda ajusta zoom em 3% por passo', self)
        self.wheel_zoom_action.setCheckable(True)
        self.wheel_zoom_action.setChecked(QSettings('CMX','CMX').value('wheel_zoom_3pct', True, type=bool))
        self.wheel_zoom_action.toggled.connect(
            lambda checked: QSettings('CMX','CMX').setValue('wheel_zoom_3pct', checked))
        tools_menu.addAction(self.wheel_zoom_action)

    def set_wheel_navigation(self, enabled):
        self.wheel_remainder = 0.0
        QSettings('CMX', 'CMX').setValue('wheel_navigation', enabled)

    def wheel_can_turn_page(self):
        if not self.book:return False
        area=self.flow if self.continuous else self.scroll
        viewport=QRectF(area.viewport().rect())
        if self.continuous:
            if not self.flow.widths:return False
            index=self.index
            x=max(8,(area.viewport().width()-self.flow.widths[index])//2)-area.horizontalScrollBar().value()
            box=QRectF(x,self.flow.tops[index]-area.verticalScrollBar().value(),self.flow.widths[index],self.flow.heights[index])
            return viewport.contains(box)
        origin=self.page.mapTo(area.viewport(),QPoint(0,0))
        boxes=[r.translated(origin) for _,r in self.page_rectangles()]
        return bool(boxes) and all(viewport.contains(r) for r in boxes)

    def handle_reader_wheel(self,event):
        ay,ax=event.angleDelta().y(),event.angleDelta().x()
        py,px=event.pixelDelta().y(),event.pixelDelta().x()
        if not any((ay,ax,py,px)):
            return False
        modifiers=event.modifiers()
        if (modifiers == Qt.KeyboardModifier.ControlModifier or
                (modifiers == Qt.KeyboardModifier.ShiftModifier and self.wheel_zoom_action.isChecked())):
            self.wheel_remainder=0.0
            units=(ay or ax)/120 if (ay or ax) else (py or px)/40
            if self.zoom_wheel_remainder*units<0:
                self.zoom_wheel_remainder=0.0
            self.zoom_wheel_remainder+=units
            steps=int(self.zoom_wheel_remainder)
            self.zoom_wheel_remainder-=steps
            if steps:
                scale=self.scale
                if self.continuous and self.flow.widths:
                    scale=self.flow.widths[self.index]/self.flow.sizes[self.index][0]
                self.set_zoom(wheel_zoom(scale,max(-8,min(8,steps))))
        elif modifiers == Qt.KeyboardModifier.NoModifier:
            # The unmodified wheel navigates pages (or scrolls through the
            # continuous strip). It must never change the zoom setting.
            self.zoom_wheel_remainder=0.0
            area=self.flow if self.continuous else self.scroll
            if not (ay or py):
                self.wheel_remainder=0.0
                bar=area.horizontalScrollBar()
                movement=px if px else ax/120*max(20,bar.singleStep())*3
                bar.setValue(bar.value()-round(movement))
            elif self.continuous:
                self.wheel_remainder=0.0
                movement=py if py else ay/120*max(20,area.verticalScrollBar().singleStep())*3
                self.flow.scroll_by(-movement)
            elif self.wheel_action.isChecked():
                units=ay/120 if ay else py/40
                if self.wheel_remainder*units<0:
                    self.wheel_remainder=0.0
                self.wheel_remainder+=units
                steps=int(self.wheel_remainder)
                self.wheel_remainder-=steps
                for _ in range(min(abs(steps),3)):
                    self.navigate(-1 if steps>0 else 1)
            else:
                self.wheel_remainder=0.0
                bar=area.verticalScrollBar()
                movement=py if py else ay/120*max(20,bar.singleStep())*3
                bar.setValue(bar.value()-round(movement))
        else:
            # Other keyboard modifiers do not trigger unexpected navigation.
            return False
        event.accept()
        return True

    def eventFilter(self, watched, event):
        if (watched is self.scroll.viewport()
                and event.type() in (QEvent.Type.Resize, QEvent.Type.Show)
                and not self.continuous and (self.fit or self.width_fit)):
            # Defer until Qt has applied the layout and coalesce rapid resize events.
            self._fit_timer.start(0)
        reading_surface = watched in (self.page, self.scroll.viewport(), self.flow.viewport())
        if event.type() == QEvent.Type.MouseButtonPress and reading_surface:
            (self.flow if self.continuous else self.scroll).setFocus()
        if reading_surface and self.text_mouse_event(watched, event):
            return True
        if event.type() == QEvent.Type.KeyPress and watched in (self.flow, self.flow.viewport()) and self.continuous:
            if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
                self.scroll_line(-1 if event.key() == Qt.Key.Key_Up else 1)
                return True
        if event.type() == QEvent.Type.Wheel and reading_surface and self.book:
            return self.handle_reader_wheel(event)
        return super().eventFilter(watched, event)

    def vertical_key(self, direction):
        if not self.book:
            return
        # Em leitura contínua ou com conteúdo ampliado, percorre o conteúdo.
        if self.continuous or self.width_fit or self.scroll.verticalScrollBar().maximum() > 0:
            self.scroll_line(direction)
        else:
            self.navigate(-direction)

    def scroll_line(self, direction):
        area = self.flow if self.continuous else self.scroll
        if self.continuous:
            self.flow.scroll_by(direction * self.flow.verticalScrollBar().singleStep())
            return
        area.verticalScrollBar().triggerAction(
            QAbstractSlider.SliderAction.SliderSingleStepAdd if direction > 0
            else QAbstractSlider.SliderAction.SliderSingleStepSub)

    def locate_sevenzip(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Selecione o executável 7z.exe do 7-Zip', '',
                                              'Executável 7-Zip (7z.exe 7z 7zz);;Todos os arquivos (*)')
        if not path:
            return
        settings = QSettings('CMX', 'CMX')
        previous = settings.value('sevenzip_path', '', str)
        settings.setValue('sevenzip_path', path)
        try:
            configure_rar_backend()
        except Exception as error:
            settings.setValue('sevenzip_path', previous)
            QMessageBox.warning(self, 'Não foi possível configurar',
                safe_message(error, 'Confira o executável selecionado e tente novamente.'))
            return
        QMessageBox.information(self, '7-Zip configurado', 'Extrator localizado. Você já pode abrir um CBR.')

    def show_navigation_help(self):
        QMessageBox.information(self, 'Navegação do CMX',
            'Com o foco na área de leitura:\n\n'
            'W: subir no conteúdo; com a página inteira visível, avançar\n'
            'S: descer no conteúdo; com a página inteira visível, voltar\n'
            '↑ / ↓: rolar para cima / baixo\n'
            'A / ← e D / →: navegar no sentido configurado\n'
            'Modo mangá: A avança; D volta\n'
            'Espaço / Shift+Espaço: rolar uma tela\n\n'
            'Roda do mouse: página anterior / próxima (na leitura paginada)\n'
            'Roda do mouse: percorre o conteúdo na leitura contínua\n'
            'Ctrl+roda: zoom de 3% por passo. Shift+roda também funciona quando ativado.\n'
            'Contínuo: setas / A / D centralizam a próxima página\n\n'
            'Ctrl+1: página inteira\nCtrl+2: página dupla\n'
            'Ctrl+3: ajustar à largura / voltar\nCtrl+4: leitura contínua\n'
            'Ctrl+G: ir à página\nF11: tela cheia\n\n'
            'PDF / EPUB: arraste para abrir as ações da seleção\n'
            'Ctrl+H: destacar; Ctrl+Shift+H: retirar destaque\n'
            'Ctrl+C: copiar; Ctrl+Alt+M: comentar\n'
            'Ctrl+F: buscar; F3 / Shift+F3: próxima / anterior; Esc: fechar busca\n'
            'F2 na lista de marcadores: renomear\n\n'
            'Se estiver na busca, clique na página para voltar a usar WASD.')

    def make_reading_menu(self):
        menu = self.menuBar().addMenu("Leitura")

        def toggle(text, value, shortcut, callback):
            item = QAction(text, self)
            item.setCheckable(True)
            item.setChecked(value)
            item.setShortcut(shortcut)
            item.toggled.connect(callback)
            menu.addAction(item)
            return item

        self.double_action = toggle("Página dupla", False, "Ctrl+2",
                                    lambda value: self.set_reading_option('double_page', value))
        self.continuous_action = toggle("Rolagem vertical contínua", False, "Ctrl+4", self.set_continuous)
        self.rtl_action = toggle("Mangá: direita para esquerda", False, "Ctrl+R",
                                 lambda value: self.set_reading_option('rtl', value))
        self.cover_action = toggle("Capa sozinha na página dupla", True, "",
                                   lambda value: self.set_reading_option('cover_alone', value))
        menu.addSeparator()
        self.width_action = QAction("Ajustar à largura / voltar ao ajuste anterior", self)
        self.width_action.setCheckable(True)
        self.width_action.setShortcut("Ctrl+3")
        self.width_action.triggered.connect(self.toggle_width)
        menu.addAction(self.width_action)
        self.export_action = QAction("Salvar página como JPEG…", self)
        self.export_action.setShortcut("Ctrl+Shift+S")
        self.export_action.triggered.connect(self.export_page)
        menu.addAction(self.export_action)
        menu.addSeparator()
        self.fullscreen_action = QAction("Tela cheia", self)
        self.fullscreen_action.setShortcut("F11")
        self.fullscreen_action.triggered.connect(self.toggle_fullscreen)
        menu.addAction(self.fullscreen_action)
        escape = QAction(self)
        escape.setShortcut("Escape")
        escape.triggered.connect(self.escape_reader)
        self.addAction(escape)
        self.dock.visibilityChanged.connect(
            lambda: QTimer.singleShot(0, self.render)
            if self.continuous and (self.fit or self.width_fit) else None)
        for key, callback in [('Home', lambda: self.move(-self.index)),
                              ('End', lambda: self.move(len(self.book.pages) - 1 - self.index) if self.book else None)]:
            item = QAction(self)
            item.setShortcut('Ctrl+' + key)
            item.triggered.connect(lambda checked=False, fn=callback: fn())
            self.addAction(item)
        for key, direction in [('Space', 1), ('Shift+Space', -1)]:
            item = QAction(self.stack)
            item.setShortcut(key)
            item.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            item.triggered.connect(lambda checked=False, step=direction: self.scroll_screen(step))
            self.stack.addAction(item)

    def escape_reader(self):
        if self.find_bar.isVisible():
            self.close_search()
        elif self.selection:
            self.selection = self.selection_start = None
            self.repaint_annotations()
        elif self.isFullScreen():
            self.showNormal()

    def continuous_scrolled(self, index, fraction):
        if getattr(self, '_reflowing', False):
            return
        if hasattr(self, 'selection_popup'):
            self.selection_popup.hide()
        if self.closed or not self.continuous:
            return
        if self.flow.centered_target is not None:
            index = self.flow.center_page_index()
            fraction = max(0.0, (self.flow.verticalScrollBar().value()-self.flow.tops[index]) / self.flow.heights[index])
        if index!=self.index and not self.selection:
            self.selection_start=None
        self.index, self.scroll_fraction = index, fraction
        self.update_controls()
        self.progress_timer.start()

    def scroll_screen(self, direction):
        area = self.flow if self.continuous else self.scroll
        bar = area.verticalScrollBar()
        distance = direction * max(1, area.viewport().height() - 40)
        if self.continuous:
            self.flow.scroll_by(distance)
        else:
            bar.setValue(bar.value() + distance)

    def view_mode(self):
        return 'width' if self.width_fit else ('page' if self.fit else 'manual')

    def set_continuous(self, enabled):
        if enabled and isinstance(self.book, PdfReflowBook) and self.book.loading:
            self.sync_reading_actions()
            self.statusBar().showMessage('Aguarde o fim do carregamento para usar o modo contínuo.', 4000)
            return
        if enabled == self.continuous:
            return
        self.progress_timer.stop()
        self.dragging_text = False
        self.continuous = enabled
        self.scroll_fraction = 0.0
        if enabled:
            self.double_page = False
            self.stack.setCurrentWidget(self.flow)
            if self.book:
                self.flow.attach(self.book, self.index, 0.0, self.view_mode(), self.scale)
            self.flow.setFocus()
        else:
            self.flow.detach()
            self.stack.setCurrentWidget(self.scroll)
            if self.book:
                self.load_display()
                self.reset_scroll()
            self.scroll.setFocus()
        self.sync_reading_actions()
        self.update_controls()
        self.save_progress()

    def toggle_width(self):
        if self.width_fit:
            self.fit, self.width_fit, self.scale = self.width_before or (True, False, 1.0)
            self.width_before = None
            self.render()
            self.save_progress()
        else:
            self.width_before = (self.fit, self.width_fit, self.scale)
            self.fit_width()

    def toggle_fullscreen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def sync_reading_actions(self):
        for action, value in [(self.double_action, self.double_page),
                              (self.rtl_action, self.rtl), (self.cover_action, self.cover_alone),
                              (self.continuous_action, self.continuous)]:
            action.blockSignals(True)
            action.setChecked(value)
            action.blockSignals(False)
        self.previous.setShortcuts([QKeySequence('Right' if self.rtl else 'Left'), QKeySequence('PgUp')])
        self.next.setShortcuts([QKeySequence('Left' if self.rtl else 'Right'), QKeySequence('PgDown')])
        self.previous.setText("Anterior →" if self.rtl else "← Anterior")
        self.next.setText("← Próxima" if self.rtl else "Próxima →")

    def set_reading_option(self, name, value):
        if name == 'double_page' and value and self.continuous:
            self.set_continuous(False)
        setattr(self, name, value)
        self.sync_reading_actions()
        if self.book:
            self.load_display()
            self.reset_scroll()
            self.save_progress()

    def spread(self):
        if not self.book:
            return []
        if self.continuous or not self.double_page or (self.cover_alone and self.index == 0):
            return [self.index]
        offset = 1 if self.cover_alone else 0
        start = offset + ((self.index - offset) // 2) * 2
        return list(range(start, min(start + 2, len(self.book.pages))))

    def navigate(self, direction):
        if self.continuous:
            self.flow.navigate_page(direction)
            return
        indices = self.spread()
        if not indices:
            return
        if direction > 0:
            target = indices[-1] + 1
        else:
            target = indices[0] - (2 if self.double_page else 1)
            target = max(0, target)
        self.move(target - self.index)

    def _refresh_remote_pages(self):
        from .cloud import remote_books
        if not isinstance(self.book, remote_books.RemoteComicArchive) or self.continuous:
            self._remote_page_timer.stop()
            return
        indices = self.spread()
        if not indices:
            self._remote_page_timer.stop()
            return
        if any(self.book.page_ready(i) for i in indices):
            self._remote_page_timer.stop()
            self.load_display()
        # Otherwise the timer stays active without blocking the UI.

    @measured
    def load_display(self):
        if self.continuous:
            self.flow.jump(self.index, self.scroll_fraction)
            self.update_controls()
            return
        self.display_indices = self.spread()
        if not self.display_indices:
            return
        pages = []
        errors = []
        for index in self.display_indices:
            try:
                pixmap = self.transform_page(self.book.pixmap(index), index)
                if pixmap.isNull():
                    raise ValueError('Empty raster')
            except Exception as error:
                from .cloud import remote_books
                waiting = isinstance(error, remote_books.RemotePagePending)
                if waiting:
                    self._remote_page_timer.start()
                else:
                    message = page_failure(error)
                    errors.append(f'Página {index + 1}: {message}')
                pixmap = QPixmap(600, 900)
                pixmap.fill(QColor('#30343b'))
                painter = QPainter(pixmap)
                painter.setPen(QColor('white'))
                painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                                 f"Carregando página {index + 1} da nuvem…" if waiting
                                 else errors[-1])
                painter.end()
            pages.append(pixmap)
        self.page_regions = []
        if len(pages) == 1:
            self.original = pages[0]
            self.page_regions = [(self.display_indices[0], QRectF(self.original.rect()))]
        else:
            ordered_indices = list(self.display_indices)
            if self.rtl:
                pages.reverse()
                ordered_indices.reverse()
            width = sum(page.width() for page in pages) + 12
            height = max(page.height() for page in pages)
            factor = min(1.0, 10000 / max(width, height), (24_000_000 / (width * height)) ** 0.5)
            canvas = QPixmap(max(1, round(width * factor)), max(1, round(height * factor)))
            canvas.fill(Qt.GlobalColor.transparent)
            painter = QPainter(canvas)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            x = 0
            for page_index, page in zip(ordered_indices, pages):
                scaled = page.scaled(max(1, round(page.width() * factor)), max(1, round(page.height() * factor)),
                                     Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                painter.drawPixmap(x, 0, scaled)
                self.page_regions.append((page_index, QRectF(x, 0, scaled.width(), scaled.height())))
                x += scaled.width() + max(1, round(12 * factor))
            painter.end()
            self.original = canvas
        if self.render() is False:
            return False
        if (type(self.book) is ComicArchive and not errors
                and os.environ.get('CMX_PREFETCH', '1') == '1'):
            self.book.prefetch_display(self.display_indices[-1] + 1)
        if errors:
            self.statusBar().showMessage(' | '.join(errors), 10000)
            return False

    def fit_width(self):
        self.fit = False
        self.width_fit = True
        self.render()
        self.save_progress()

    def save_jpeg(self, index, path):
        """Exporta a página individual, sem o zoom ou a composição dupla."""
        pixmap = self.book.pixmap(index)
        canvas = QPixmap(pixmap.size())
        canvas.fill(Qt.GlobalColor.white)
        painter = QPainter(canvas)
        painter.drawPixmap(0, 0, pixmap)
        painter.end()
        if not canvas.save(str(path), 'JPEG', 95):
            raise OSError("Não foi possível salvar. Confira o local e as permissões da pasta.")

    def export_page(self):
        if not self.book:
            return
        index = self.index
        indices = self.spread()
        if len(indices) > 1:
            labels = [f"Página {i + 1}" for i in indices]
            choice, ok = QInputDialog.getItem(self, "Exportar página", "Escolha a página:", labels,
                                             indices.index(self.index), False)
            if not ok:
                return
            index = indices[labels.index(choice)]
        suggested = f"{safe_name(Path(self.current_path).stem, 'documento')}_pagina_{index + 1:04d}.jpg"
        path, _ = QFileDialog.getSaveFileName(self, "Salvar página como JPEG", suggested,
                                             "Imagem JPEG (*.jpg *.jpeg)")
        if not path:
            return
        if Path(path).suffix.lower() not in {'.jpg', '.jpeg'}:
            path += '.jpg'
            if Path(path).exists() and QMessageBox.question(self, "Substituir imagem?",
                    f"O arquivo já existe:\n{safe_name(Path(path).name, 'imagem')}\nDeseja substituí-lo?") != QMessageBox.StandardButton.Yes:
                return
        try:
            self.save_jpeg(index, path)
            self.statusBar().showMessage(
                f"Página {index + 1} salva em {safe_name(Path(path).name, 'imagem')}", 8000)
        except Exception as error:
            QMessageBox.warning(self, "Erro ao exportar",
                failure('CMX-STORAGE-001', error))

    def make_library_panel(self):
        self.dock = QDockWidget("Biblioteca", self)
        self.dock.setMinimumWidth(245)
        panel = QWidget()
        layout = QVBoxLayout(panel)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar título ou coleção…")
        self.search.textChanged.connect(self.refresh_library)
        layout.addWidget(self.search)
        self.titles = QListWidget()
        self._titles_more = False
        self.titles.verticalScrollBar().valueChanged.connect(self._scroll_titles)
        self.titles.itemDoubleClicked.connect(
            lambda item: self.open_book(item.data(Qt.ItemDataRole.UserRole)))
        layout.addWidget(self.titles)
        for text, callback in [("Abrir selecionado", self.open_selected),
                               ("Definir coleção", self.set_collection),
                               ("Remover da biblioteca", self.remove_selected)]:
            button = QPushButton(text)
            button.clicked.connect(lambda checked=False, fn=callback: fn())
            layout.addWidget(button)
        layout.addWidget(QLabel("Marcadores da leitura atual"))
        self.marks_list = QListWidget()
        self.marks_list.setMaximumHeight(210)
        self.marks_list.setSpacing(5)
        self.marks_list.itemDoubleClicked.connect(self.goto_bookmark)
        layout.addWidget(self.marks_list)
        rename = QPushButton('Renomear marcador selecionado')
        rename.clicked.connect(self.rename_bookmark)
        layout.addWidget(rename)
        remove_mark = QPushButton('Excluir marcador selecionado')
        remove_mark.clicked.connect(self.delete_selected_mark)
        layout.addWidget(remove_mark)
        rename_action = QAction(self.marks_list)
        rename_action.setShortcut('F2')
        rename_action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        rename_action.triggered.connect(self.rename_bookmark)
        self.marks_list.addAction(rename_action)
        note = QLabel("Abra um CBZ, CBR, PDF ou EPUB para adicioná-lo.\nDuplo clique em um título ou marcador para ler.")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.dock.setWidget(panel)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.dock)
        menu = self.menuBar().addMenu("Exibir")
        menu.addAction(self.dock.toggleViewAction())

    def refresh_library(self):
        selected = self.selected_path()
        previous_count = self.titles.count()
        self._titles_more = False
        self.titles.clear()
        self._titles_after = None
        self._titles_query = self.search.text().strip()
        self._load_titles(selected)
        while (selected and self._titles_more and not self.selected_path()
               and self.titles.count() <= previous_count):
            self._load_titles(selected)

    def _scroll_titles(self, value):
        bar = self.titles.verticalScrollBar()
        if self._titles_more and value >= bar.maximum() - 5:
            self._load_titles()

    def _load_titles(self, selected=None):
        self._titles_more = False
        rows = self.library.books_page(100, self._titles_after, self._titles_query)
        for row in rows:
            title = safe_name(row['title'], 'Documento')
            item = QListWidgetItem(
                f"{title}\n{row['collection']} · Página {row['page'] + 1} de {row['total']}")
            item.setData(Qt.ItemDataRole.UserRole, row['path'])
            item.setToolTip(f"{title}\n{row['collection']} · Página {row['page'] + 1} de {row['total']}")
            self.titles.addItem(item)
            if row['path'] == selected:
                self.titles.setCurrentItem(item)
        if rows:
            self._titles_after = rows[-1]
        self._titles_more = len(rows) == 100

    def selected_path(self):
        item = self.titles.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def open_selected(self):
        path = self.selected_path()
        if path:
            self.open_book(path)

    def storage_write(self, callback):
        try:
            callback()
            self.storage_warning = False
            return True
        except (sqlite3.Error, OSError) as error:
            message = failure('CMX-STORAGE-001', error)
            if not self.storage_warning:
                QMessageBox.warning(self, "Falha ao salvar", message)
            self.storage_warning = True
            return False

    def save_progress(self):
        self.progress_timer.stop()
        if self.closed:
            return
        if self.book is not None and self.current_path:
            if self.storage_write(lambda: self.library.save(
                    self.current_path, self.index, self.fit, self.scale,
                    (self.double_page, self.rtl, self.cover_alone, self.width_fit),
                    (self.continuous, self.scroll_fraction))):
                if isinstance(self.book, EpubBook):
                    self.storage_write(lambda: self.library.save_epub_location(self.current_path,
                        self.current_text_location()))
                if isinstance(self.book,(PdfBook,PdfReflowBook)) and not isinstance(self.book,FixedEpubBook):
                    source=self.book.split_page(self.index)[0] if isinstance(self.book,PdfReflowBook) else self.index
                    self.storage_write(lambda:self.library.save_pdf_mode(self.current_path,isinstance(self.book,PdfReflowBook),source))
                self.refresh_library()

    def display_marks(self):
        rows=self.library.named_marks(self.current_path) if self.current_path else []
        if isinstance(self.book,PdfReflowBook):
            return [self.book.project_record(r,'excerpt') for r in rows]
        return rows

    def unified_marks(self):
        path = self.library.key(self.current_path)
        rows = {row['id']: dict(row) for row in self.display_marks()}
        # Only coalesce identical selections with a known position.
        def location(row, text):
            if row['page'] < 0 or not text:
                return None
            position = row['anchor'] or row['rectangles']
            if not position or position == '[]':
                return None
            return row['page'], text, position

        excerpts = {location(row, row['excerpt']): row['id'] for row in rows.values()}
        # Negative IDs distinguish highlights from bookmarks with the same SQLite ID.
        for note in self.annotation_rows:
            if note['kind'] != 'highlight' or note['path'] != path:
                continue
            key = location(note, note['text'])
            paired = rows.pop(excerpts.pop(key, None), None) if key else None
            title = (paired and paired['name']) or note.get('marker_name')
            rows[-note['id']] = dict(note, id=-note['id'], excerpt=note['text'],
                paired_id=paired['id'] if paired else None,
                name=title or ' '.join(note['text'].split())[:60] or 'Trecho')
        return sorted(rows.values(), key=lambda r: r['page'])

    def _list_action_row(self, view, item, title, *, edit=None, remove=None, jump=None):
        """One distinct line per entry, with controls aligned to its right."""
        view.addItem(item)
        item.setSizeHint(QSize(200, 42))
        card = QFrame()
        card.setObjectName('readerEntryRow')
        card.setStyleSheet('QFrame#readerEntryRow {background:#31312f;border:1px solid #585853;'
                           'border-radius:7px;} QToolButton {background:transparent;'
                           'color:#ffdf4d;border:0px;font-size:16px;}')
        line = QHBoxLayout(card)
        line.setContentsMargins(7,2,4,2)
        line.setSpacing(3)
        opening = QPushButton(title)
        opening.setFlat(True)
        opening.setToolTip(title)
        opening.setStyleSheet('text-align:left;color:#f5f3e9;background:transparent;'
                              'border:none;padding:1px;')
        if jump is not None:
            opening.clicked.connect(lambda checked=False, fn=jump: fn())
        line.addWidget(opening, 1)
        for symbol, tooltip, action in (('✎', 'Renomear marcador', edit),
                                        ('×', 'Excluir item', remove)):
            if action is None:
                continue
            button = QToolButton(card)
            button.setText(symbol)
            button.setToolTip(tooltip)
            button.setAccessibleName(tooltip + ': ' + title)
            button.setFixedSize(27,27)
            button.clicked.connect(lambda checked=False, fn=action: fn())
            line.addWidget(button)
        view.setItemWidget(item, card)

    def refresh_marks(self):
        rows = self.unified_marks() if self.current_path else []
        signature = (self.current_path, tuple((r['id'], r['page'], r['name']) for r in rows))
        if signature != getattr(self, '_marks_signature', None):
            selected = self.marks_list.currentItem()
            selected_mark = selected.data(Qt.ItemDataRole.UserRole + 1) if selected else None
            for view in (self.marks_list, self.sidebar_marks):
                view.clear()
                for row in rows:
                    index = row['page']
                    if self.book is not None and index < len(self.book.pages):
                        title = (f"{row['name']} · p. {index + 1}" if row['name'] else f"Página {index + 1}")
                        if index < 0:
                            title = (row['name'] or 'Marcador') + ' · trecho não localizado'
                        item = QListWidgetItem(title)
                        item.setToolTip(row['excerpt'] or title)
                        item.setData(Qt.ItemDataRole.UserRole, index)
                        item.setData(Qt.ItemDataRole.UserRole + 1, row['id'])
                        mark_id = row['id']
                        self._list_action_row(view, item, title,
                            jump=lambda i=item: self.goto_bookmark(i),
                            edit=lambda mid=mark_id: self.rename_bookmark_by_id(mid),
                            remove=lambda mid=mark_id: self.delete_mark_by_id(mid))
                        if selected_mark == mark_id:
                            view.setCurrentItem(item)
            self.sidebar_marks_label.setVisible(bool(rows))
            self.sidebar_marks.setVisible(bool(rows))
            self._marks_signature = signature
        marks = [r['page'] for r in rows if r['id'] > 0 and not r['excerpt']]
        if isinstance(self.book,PdfReflowBook):
            source=self.book.split_page(self.index)[0]
            marks=([self.index] if any(r['page']==source and not r['excerpt']
                for r in self.library.named_marks(self.current_path)) else [])
        self.bookmark.setText('Marcar/desmarcar…' if len(self.spread()) > 1 else
                             ('Desmarcar página' if self.index in marks else 'Marcar página'))

    def delete_mark_by_id(self, mark_id):
        if self.current_path is not None and mark_id is not None:
            if mark_id < 0:
                row = next((r for r in self.unified_marks() if r['id'] == mark_id), None)
                if row and row.get('paired_id'):
                    if self.storage_write(lambda: self.library.delete_paired_marker(
                            self.current_path, row['paired_id'], -mark_id)):
                        self.refresh_annotations()
                    return
                return self.remove_highlight_by_id(-mark_id)
            if self.storage_write(lambda: self.library.remove_mark(self.current_path,mark_id)):
                self.refresh_marks()

    def delete_selected_mark(self):
        item = self.marks_list.currentItem()
        if item:
            self.delete_mark_by_id(item.data(Qt.ItemDataRole.UserRole + 1))

    def rename_bookmark_by_id(self, mark_id):
        if not self.current_path or mark_id is None:
            return
        row = next((r for r in self.unified_marks() if r['id'] == mark_id), None)
        if row is None:
            return
        name, ok = QInputDialog.getText(self, 'Renomear marcador',
            f"Nome do marcador da página {row['page'] + 1}:", text=row['name'])
        if ok and mark_id < 0:
            if self.storage_write(lambda: self.library.rename_highlight(
                    self.current_path, -mark_id, name, row.get('paired_id'))):
                self.refresh_annotations()
            return
        if ok and self.storage_write(lambda: self.library.rename_mark(
                self.current_path, row['page'], name, mark_id)):
            self.refresh_marks()

    def rename_bookmark(self):
        item = self.marks_list.currentItem()
        if item:
            self.rename_bookmark_by_id(item.data(Qt.ItemDataRole.UserRole + 1))
        else:
            self.statusBar().showMessage('Selecione um marcador para renomear.', 5000)

    def toggle_bookmark(self):
        if self.current_path:
            index = self.index
            indices = self.spread()
            if len(indices) > 1:
                marked = [r['page'] for r in self.library.named_marks(self.current_path) if not r['excerpt']]
                labels=[]
                for i in indices:
                    original=self.book.split_page(i)[0] if isinstance(self.book,PdfReflowBook) else i
                    label=f'Página {i+1}'
                    if isinstance(self.book,PdfReflowBook):label+=f' (original {original+1})'
                    labels.append(label+(' (marcada)' if original in marked else ''))
                value, ok = QInputDialog.getItem(self, "Marcador", "Marcar ou desmarcar:", labels,
                                                indices.index(index), False)
                if not ok:
                    return
                index = indices[labels.index(value)]
            if isinstance(self.book,PdfReflowBook):
                index=self.book.split_page(index)[0]
            self.storage_write(lambda: self.library.toggle_mark(self.current_path, index))
            self.storage_write(self.capture_new_anchors)
            self.refresh_marks()

    def jump_to_page(self):
        if self.book:
            value, ok = QInputDialog.getInt(self, "Ir à página", "Página:",
                                           self.index + 1, 1, len(self.book.pages))
            if ok:
                self.move(value - 1 - self.index)

    def set_collection(self):
        path = self.selected_path()
        if path:
            row = self.library.get(path)
            name, ok = QInputDialog.getText(self, "Coleção", "Nome da coleção:", text=row['collection'])
            if ok and name.strip():
                self.storage_write(lambda: self.library.collection(path, name.strip()))
                self.refresh_library()

    def remove_selected(self):
        path = self.selected_path()
        if not path:
            return
        answer = QMessageBox.question(self, "Remover da biblioteca",
            "Remover o título, seu progresso e seus marcadores?\nO arquivo continuará no computador.")
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self.storage_write(lambda: self.library.remove(path)):
            if path == self.current_path:
                self.progress_timer.stop()
                self.flow.detach()
                self.stack.setCurrentWidget(self.scroll)
                self.reset_pdf_state()
                self._sessions.close()
                self.book.close()
                self.book = None
                self.current_path = None
                self.original = QPixmap()
                self.index = 0
                self.page.clear()
                self.page.setText("Abra um arquivo ou selecione um título na biblioteca.")
                self.page.resize(600, 300)
                self.setWindowTitle(f"Reader Comix {__version__} — Biblioteca e leitor")
                self.update_controls()
            self.refresh_library()

    def open_drive(self):
        """Explicit Drive selection: opt-in remote ranges or the approved offline cache."""
        from .ui.drive_dialog import DriveDialog
        dialog = DriveDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.file_to_open:
            self.open_book(str(dialog.file_to_open), display_name=dialog.file_display_name,
                           remote_document=dialog.remote_document)

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Abrir arquivo", "",
            "Leituras (*.cbz *.cbr *.zip *.rar *.pdf *.epub);;EPUB (*.epub);;PDF (*.pdf);;CBZ / ZIP (*.cbz *.zip);;CBR / RAR (*.cbr *.rar)")
        if path:
            self.open_book(path)

    @measured
    def open_book(self, path, pdf_adaptive=None, source_page=None, display_name=None,
                  remote_document=None):
        if self.closed or self._opening or getattr(self, '_reflowing', False):
            return False
        token = self._sessions.begin()
        self._opening = True
        previous = self.book
        if isinstance(previous, PdfReflowBook):
            previous.pause_loading(True)
        try:
            return self._open_candidate(token, path, pdf_adaptive, source_page,
                                        display_name, remote_document)
        finally:
            self._opening = False
            if self._sessions.abort(token) and self.book is previous:
                if isinstance(previous, PdfReflowBook):
                    previous.pause_loading(self.isMinimized())
                if self.home.isVisible():
                    self.home.poll.start()
                    self.home.loader.start(30)

    def _discard_candidate(self, candidate):
        try:
            candidate.close()
        except Exception as error:
            self.statusBar().showMessage(failure('CMX-OPEN-001', error), 10000)

    def _open_candidate(self, token, path, pdf_adaptive, source_page, display_name, remote_document):
        active_remote = (remote_document or
            (getattr(self, '_active_remote_document', None) if str(path) == str(self.current_path) else None))
        if Path(path).suffix.lower() == '.cmxremote' and active_remote is None:
            QMessageBox.information(self, 'Leitura na nuvem',
                'Esta referência requer uma sessão ativa. Abra o Google Drive e selecione '
                'Ler na nuvem. Para leitura sem internet, use Baixar para leitura offline.')
            return False
        if active_remote is not None and bool(pdf_adaptive):
            QMessageBox.information(self, 'PDF adaptável',
                'O PDF adaptável e o OCR precisam do arquivo completo nesta versão. '
                'No Google Drive, escolha Baixar para leitura offline.')
            return False
        if not Path(path).is_file():
            QMessageBox.warning(self, "Arquivo não encontrado",
                                failure('CMX-OPEN-001', FileNotFoundError()))
            return False
        started_at = time.perf_counter()
        self.save_progress()
        self.home.loader.stop()
        self.home.poll.stop()
        candidate = None
        migration_note = None
        progress = QProgressDialog('Preparando leitura…', 'Cancelar', 0, 0, self)
        progress.setWindowTitle(f'Reader Comix {__version__}')
        progress.setWindowModality(Qt.WindowModality.ApplicationModal)
        progress.setMinimumDuration(350)
        def preparing(done, total):
            progress.setRange(0, total + 1)
            progress.setValue(done)
            if progress.wasCanceled():
                raise ReadingCancelled()
        try:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                # Open PDFs in original layout by default. Reflowing all pages
                # is intentionally restricted to an explicit user request.
                desired = bool(pdf_adaptive) if pdf_adaptive is not None else False
                records={} if active_remote is not None else self.library.ocr_records(path)
                if active_remote is not None:
                    candidate = active_remote.open_book()
                else:
                    if desired:
                        saved_row = self.library.get(path)
                        resume = self.library.pdf_mode(path)[1]
                        if resume is None:
                            resume = saved_row['page'] if saved_row else 0
                        if source_page is not None:
                            resume = source_page
                        location = self.library.epub_location(path)
                        # Unloaded annotation targets cannot be projected safely.
                        incremental = (resume == 0 and
                            (not location or location.get('href') == 'pdf/page/0') and
                            not self.library.scroll_position(path)[0] and
                            not self.library.named_marks(path) and not self.library.highlights(path))
                        candidate = PdfReflowBook(path, None if incremental else preparing,
                                                  records, progressive=incremental)
                    else:
                        candidate = open_document(path, preparing, records)
                if not len(candidate.pages):
                    raise ValueError('Empty document')
                loaded_at = time.perf_counter()
                if isinstance(candidate, EpubBook):
                    typography = self.library.typography(path)
                    theme, margin = self.library.appearance(path)
                    alignment = self.library.alignment(path)
                    if typography or margin != 'medium' or alignment != 'original':
                        candidate.reflow(typography, preparing, margin, alignment)
                    candidate.set_theme(theme)
            finally:
                QApplication.restoreOverrideCursor()
                progress.close()
            saved = self.library.get(path)
            target = min(max(0, saved['page']), len(candidate.pages) - 1) if saved else 0
        except Exception as error:
            if candidate is not None:
                self._discard_candidate(candidate)
            if not isinstance(error, ReadingCancelled):
                code = ('CMX-STORAGE-001' if isinstance(error, sqlite3.Error) else
                        'CMX-NETWORK-001' if active_remote is not None else 'CMX-OPEN-001')
                QMessageBox.warning(self, "Não foi possível abrir", failure(code, error))
            return False
        partial = isinstance(candidate, PdfReflowBook) and candidate.loading
        registered_total = (saved['total'] if saved else candidate.source_count) if partial else len(candidate.pages)
        if not self.storage_write(lambda: self.library.add(path, registered_total)):
            self._discard_candidate(candidate)
            return False
        if isinstance(candidate,PdfReflowBook):
            try:
                self.library.capture_anchors(path,candidate)
                location=self.library.epub_location(path)
                restored=candidate.resolve_location(location) if location else None
                original=source_page if source_page is not None else self.library.pdf_mode(path)[1]
                same_source=restored is not None and source_page==candidate.split_page(restored)[0]
                if (source_page is not None and not same_source) or restored is None:
                    original=original if original is not None else (saved['page'] if saved else 0)
                    target=candidate.offsets[max(0,min(original,candidate.source_count-1))]
                else:
                    target=restored
            except (sqlite3.Error,ValueError,TypeError) as error:
                self._discard_candidate(candidate)
                QMessageBox.warning(self,'Não foi possível recuperar as anotações',
                    failure('CMX-STORAGE-001', error))
                return False
        elif isinstance(candidate,PdfBook) and not isinstance(candidate,FixedEpubBook):
            try:
                original = source_page if source_page is not None else self.library.pdf_mode(path)[1]
            except sqlite3.Error as error:
                self._discard_candidate(candidate)
                QMessageBox.warning(self, 'Leitura salva', failure('CMX-STORAGE-001', error))
                return False
            if original is not None:target=max(0,min(original,len(candidate.pages)-1))
        elif isinstance(candidate, EpubBook):
            try:
                restored, migration_note = self.library.prepare_epub(path, candidate, saved)
                self.library.capture_anchors(path,candidate)
                with self.library.db:
                    self.library.reflow_records(path,candidate)
                if restored is not None:
                    target = restored
            except (sqlite3.Error, ValueError, TypeError) as error:
                self._discard_candidate(candidate)
                QMessageBox.warning(self, 'Não foi possível recuperar a leitura',
                    failure('CMX-STORAGE-001', error))
                if self.home.isVisible():
                    self.home.poll.start()
                return False
        if isinstance(candidate,(PdfBook,PdfReflowBook)) and not isinstance(candidate,FixedEpubBook):
            original=candidate.split_page(target)[0] if isinstance(candidate,PdfReflowBook) else target
            if not self.storage_write(lambda:self.library.save_pdf_mode(path,isinstance(candidate,PdfReflowBook),original)):
                self._discard_candidate(candidate)
                return False
        # Recover settings while the previous session can still be resumed.
        try:
            visual = self.library.visual(path)
            options = self.library.options(path)
            scroll = self.library.scroll_position(path)
            if isinstance(candidate, EpubBook):
                location = self.library.epub_location(path)
                scroll = scroll[0], float(location.get('fraction', 0)) if location else 0.0
            registered = self.library.get(path)
        except (sqlite3.Error, OSError, TypeError, ValueError) as error:
            self._discard_candidate(candidate)
            QMessageBox.warning(self, 'Leitura salva', failure('CMX-STORAGE-001', error))
            return False
        if not self._sessions.commit(token):
            self._discard_candidate(candidate)
            return False
        self._remote_page_timer.stop()
        self.reset_pdf_state()
        if self.book is not None:
            self.flow.detach()
            self.book.close()
        self.statusBar().clearMessage()
        self.book = candidate
        self._active_token = token
        self._active_remote_document = active_remote
        if hasattr(self,'home'):
            self.home.loader.stop()
            self.home.poll.stop()
            self.screens.setCurrentWidget(self.reading_screen)
            self.reading_bar.hide()
            self.menuBar().hide()
            self.dock.hide()
        self.pdf_search_text = ''
        self.current_path = self.library.key(path)
        if hasattr(self, 'translation_dock'):
            self.translation_dock.bind_document()
        self.refresh_annotations()
        self.wheel_remainder = 0.0
        self.filter_mode, self.filter_strength = visual
        if isinstance(self.book, TEXT_BOOKS) and self.filter_mode in ('dark', 'sepia'):
            theme, margin = self.library.appearance(path)
            def migrate_theme():
                with self.library.db:
                    self.library.save_appearance(path, theme, margin)
                    self.library.db.execute('INSERT OR REPLACE INTO image_preferences VALUES(?,?,?)',
                                            (self.current_path, 'original', 100))
            self.storage_write(migrate_theme)
            self.filter_mode, self.filter_strength = 'original', 100
        if self.filter_mode != 'original':
            try:
                import PIL
            except ImportError:
                self.filter_mode = 'original'
                QMessageBox.warning(self, 'Filtro indisponível',
                    'Instale Pillow para recuperar o filtro deste título. A leitura continuará sem filtro.')
        # Deprecated filters stay understood for existing database entries,
        # but are never selected as hidden controls in the Release 2 UI.
        text_book = isinstance(self.book, TEXT_BOOKS)
        if self.filter_mode not in visible_filter_modes(text_book):
            self.filter_mode = 'original'
            self.filter_strength = 100
        self.filter_actions[self.filter_mode].setChecked(True)
        self.sync_filter_slider()
        self.index = target
        self.fit = bool(saved['fit']) if saved else True
        self.scale = max(0.1, min(4.0, saved['scale'])) if saved else 1.0
        self.double_page, self.rtl, self.cover_alone, self.width_fit = options
        self.continuous, self.scroll_fraction = scroll
        if source_page is not None:
            self.scroll_fraction=0.0
        self.width_before = None
        if self.continuous:
            self.double_page = False
            self.stack.setCurrentWidget(self.flow)
            self.flow.attach(self.book, self.index, self.scroll_fraction, self.view_mode(), self.scale)
            self.flow.setFocus()
        else:
            self.stack.setCurrentWidget(self.scroll)
            self.scroll.setFocus()
        self.sync_reading_actions()
        if display_name:
            label = safe_name(display_name, '')
            if label:
                try:
                    with self.library.db:
                        self.library.db.execute('UPDATE books SET title=? WHERE path=?',
                                                (label[:240], self.library.key(path)))
                except sqlite3.Error as error:
                    report_error('CMX-STORAGE-001', error)  # Optional cached label.
        friendly_name = safe_name(display_name or (registered['title'] if registered and
                            Path(path).parent.parent.name == 'google_drive_cache'
                            else Path(path).name), 'Documento')
        self.setWindowTitle(f"Reader Comix {__version__} — {friendly_name}")
        displayed = self.load_display()
        self.reset_scroll()
        self.save_progress()
        self.last_open_metrics = {'engine_seconds': round(loaded_at-started_at,3),
                                  'total_seconds': round(time.perf_counter()-started_at,3),
                                  'format': active_remote.item.extension if active_remote is not None else Path(path).suffix.lower(),
                                  'adaptive': isinstance(self.book,PdfReflowBook)}
        if os.environ.get('READER_COMIX_DEBUG_OPEN') == '1':
            print('READER_OPEN', json.dumps(self.last_open_metrics, ensure_ascii=False), flush=True)
        render_failed = displayed is False
        if not render_failed and active_remote is not None:
            self.statusBar().showMessage('Leitura remota: ' + active_remote.status +
                '  OCR e PDF adaptável exigem baixar o arquivo.', 12000)
        elif not render_failed and isinstance(self.book,PdfBook) and not isinstance(self.book,FixedEpubBook):
            self.statusBar().showMessage(
                f'PDF original aberto em {self.last_open_metrics["total_seconds"]:.2f} s. '
                'Modo adaptável disponível para ativação manual.', 7000)
        if partial:
            self._sessions.pause(self.isMinimized())
            candidate.pause_loading(not self._sessions.runnable(token))
            candidate.schedule_loading(
                lambda loaded: self._pdf_loaded_page(loaded) if self._sessions.current(token) else None,
                lambda error: self._pdf_loading_failed(candidate, error))
        if migration_note:
            QMessageBox.information(self, 'Posição de leitura', migration_note)
        if not render_failed and isinstance(self.book, EpubBook) and self.book.package.warnings:
            self.statusBar().showMessage(' '.join(sorted(self.book.package.warnings)), 12000)
        return True

    def _pdf_loading_failed(self, book, error):
        if self.closed or self.book is not book:
            return
        # The engine closed the failed source. Do not save from that object.
        self.book = None
        self.show_home()
        QMessageBox.warning(self, 'PDF adaptável',
            failure('CMX-OPEN-001', error))

    def _pdf_loaded_page(self, book):
        if self.closed or self.book is not book:
            return
        if not book.loading:
            path = self.current_path
            self.storage_write(lambda: self.library.add(path, len(book.pages)))
            if self.book is not book:
                return
            self.update_controls()
            self.refresh_library()
            self.statusBar().showMessage(' '.join(sorted(book.package.warnings)), 12000)
        elif len(book.chapters) == 2 or len(book.chapters) % 10 == 0:
            self.update_controls()
        elif self.index + 1 < len(book.pages):
            self.next.setEnabled(True)
        if getattr(book, '_advance_from', None) == self.index and self.index+1 < len(book.pages):
            book._advance_from = None
            self.move(1)
        if (self.pdf_search_text and not self.search_debounce.isActive()
                and not self.search_timer.isActive() and self.search_page < len(book.pages)):
            self.search_timer.start(0)

    def move(self, delta):
        self.selection_popup.hide()
        if self.book is None:
            return
        target = self.index + delta
        if isinstance(self.book, PdfReflowBook) and self.book.loading:
            self.book._advance_from = self.index if delta == 1 and target == len(self.book.pages) else None
        if not 0 <= target < len(self.book.pages):
            return
        self.selection = self.selection_start = None
        self.dragging_text = False
        if self.continuous:
            self.flow.jump(target, 0.0, smooth=True)
            return
        self.index = target
        self.scroll_fraction = 0.0
        self.load_display()
        self.reset_scroll()
        self.save_progress()

    def reset_scroll(self):
        if self.continuous:
            return
        QTimer.singleShot(0, lambda: self.scroll.verticalScrollBar().setValue(0))
        QTimer.singleShot(0, lambda: self.scroll.horizontalScrollBar().setValue(0))

    def zoom(self, factor):
        if not self.book:
            return
        if self.continuous and self.flow.widths:
            self.scale = self.flow.widths[self.index] / self.flow.sizes[self.index][0]
        self.set_zoom(self.scale * factor)

    def set_zoom(self, scale):
        if not self.book:
            return
        self.fit = False
        self.width_fit = False
        self.width_before = None
        self.scale = max(0.1, min(4.0, scale))
        self.render()
        self.save_progress()

    def actual_size(self):
        self.set_zoom(1.0)

    def fit_page(self):
        self.fit = True
        self.width_fit = False
        self.width_before = None
        self.render()
        self.save_progress()

    def _paged_fit_geometry(self):
        if self.fit:
            viewport = self.scroll.viewport().size()
            return ('page', viewport.width(), viewport.height())
        if self.width_fit:
            # Use the width before optional scrollbars: the existing 24px
            # allowance reserves space for the vertical bar without an
            # oscillation when it appears or disappears.
            return ('width', self.scroll.maximumViewportSize().width(), 0)
        return None

    def _refit_paged_viewport(self):
        if (self.closed or not self.book or self.continuous
                or getattr(self, '_reflowing', False) or self.original.isNull()
                or not self.scroll.isVisible() or self.isMinimized()):
            return
        geometry = self._paged_fit_geometry()
        # Scrollbar changes can trigger another resize during render. Refit
        # only if the dimensions used by the active fit mode really changed.
        if geometry is not None and geometry != self._fit_geometry:
            self.render()

    def render(self):
        try:
            self._render_current()
            current = self.statusBar().currentMessage()
            if 'CMX-RENDER-001' in current or (current.startswith('Página ') and 'CMX-NETWORK-001' in current):
                self.statusBar().clearMessage()
        except Exception as error:
            self._fit_timer.stop()
            self.page.clear()
            self.statusBar().showMessage(failure('CMX-RENDER-001', error), 10000)
            return False

    def _render_current(self):
        self.sync_reading_background()
        if getattr(self, '_reflowing', False):
            return
        if hasattr(self, 'selection_popup'):
            self.selection_popup.hide()
        if self.closed:
            return
        if self.continuous:
            if self.book:
                self.flow.set_mode(self.view_mode(), self.scale)
                self.update_controls()
            return
        if self.original.isNull():
            return
        self._fit_geometry = self._paged_fit_geometry()
        if self.fit:
            _, width, height = self._fit_geometry
            self.scale = min(max(1, width - 6) / self.original.width(),
                             max(1, height - 6) / self.original.height())
        elif self.width_fit:
            _, width, _ = self._fit_geometry
            self.scale = max(1, width - 24) / self.original.width()
        # Limita a imagem exibida para evitar alocações excessivas com zoom alto.
        safe_scale = min(self.scale, 12000 / max(self.original.width(), self.original.height()),
                         (24_000_000 / (self.original.width() * self.original.height())) ** 0.5)
        self.scale = safe_scale
        width = max(1, round(self.original.width() * safe_scale))
        height = max(1, round(self.original.height() * safe_scale))
        display = self.original.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatio,
                                       Qt.TransformationMode.SmoothTransformation)
        if display.isNull():
            raise ValueError('Empty scaled raster')
        self.page_shadow.setEnabled(display.width() < self.scroll.viewport().width()
                                    and display.height() <= self.scroll.viewport().height())
        self.page.setPixmap(display)
        self.page.resize(display.size())
        self.update_controls()

    def update_controls(self):
        if hasattr(self, 'translation_dock') and self.translation_dock.isVisible():
            self.translation_dock.sync_page()
        total = len(self.book.pages) if self.book else 0
        indices = self.spread()
        self.previous.setEnabled(bool(indices) and indices[0] > 0)
        self.next.setEnabled(bool(indices) and (indices[-1] < total - 1 or
                             (isinstance(self.book, PdfReflowBook) and self.book.loading)))
        if self.continuous and self.book:
            bar = self.flow.verticalScrollBar()
            self.previous.setEnabled(bar.value() > bar.minimum())
            self.next.setEnabled(bar.value() < bar.maximum())
        for item in (self.zoom_in, self.zoom_out, self.actual, self.fitted, self.width_action):
            item.setEnabled(bool(self.book))
        self.width_action.setChecked(self.width_fit)
        if isinstance(self.book, TEXT_BOOKS) and self.current_path:
            theme = self.library.appearance(self.current_path)[0]
            if theme == 'auto':
                theme = 'black' if system_is_dark() else 'white'
            active_filter = (self.filter_mode if self.filter_mode != 'original' else
                             {'black': 'dark', 'sepia': 'sepia', 'white': 'original'}[theme])
            self.filter_actions[active_filter].setChecked(True)
        self.export_action.setEnabled(total > 0)
        self.strength_action.setEnabled(bool(total) and self.filter_mode in ('bw', 'sepia', 'sharp'))
        self.update_reading_tool_visibility()
        self.pdf_search.setEnabled(isinstance(self.book, TEXT_BOOKS))
        self.outline_action.setEnabled(isinstance(self.book, TEXT_BOOKS))
        self.update_search_controls()
        self.highlight_action.setEnabled(isinstance(self.book, TEXT_BOOKS))
        self.remove_highlight_action.setEnabled(isinstance(self.book,TEXT_BOOKS))
        is_pdf=isinstance(self.book,(PdfBook,PdfReflowBook)) and not isinstance(self.book,FixedEpubBook)
        adapted=isinstance(self.book,PdfReflowBook)
        self.pdf_adaptive_action.setEnabled(is_pdf and not bool(getattr(self, '_active_remote_document', None)))
        self.ocr_action.setEnabled(is_pdf and not bool(getattr(self, '_active_remote_document', None)))
        if hasattr(self,'ocr_button'):
            self.ocr_button.setEnabled(is_pdf and not bool(getattr(self, '_active_remote_document', None)))
        self.pdf_adaptive_action.setChecked(adapted)
        if hasattr(self,'pdf_mode_button'):
            self.pdf_mode_button.setEnabled(is_pdf and not bool(getattr(self, '_active_remote_document', None)))
            self.pdf_mode_note.setVisible(is_pdf)
            self.pdf_mode_button.setText('Voltar ao PDF original' if adapted else 'Ativar PDF adaptável')
            note='Texto reorganizado. Confira tabelas e fórmulas no original.' if adapted else 'Diagramação original do PDF.'
            if getattr(self, '_active_remote_document', None) is not None:
                note=('PDF remoto em modo original. OCR, PDF adaptável e Fundo escuro '
                      'com preservação de imagens exigem baixar o arquivo para leitura offline.')
            if adapted:
                chapter=self.book.chapters[self.book.split_page(self.index)[0]]
                if chapter.get('facsimile'):
                    note=('Página ilustrada preservada como imagem no modo adaptável para evitar perda de fotografias. '
                          'Para selecionar texto OCR desta página, volte ao PDF original.')
                elif chapter.get('tables'):
                    note=('Tabela mantida visualmente no PDF adaptável. Para selecionar células ou conferir a '
                          'diagramação, use o PDF original.')
                elif chapter.get('mixed'):
                    note=('Página mista: texto digital e OCR reunidos; palavras sobrepostas não são duplicadas. '
                          'Confira fotos e demais detalhes no original.')
                elif chapter.get('from_ocr'):
                    note='PDF adaptável após OCR: texto reorganizado. Ajuste fonte, tamanho e margens em Aa. Confira os termos reconhecidos no original.'
                elif chapter['fallback']:
                    note='Página sem texto extraível: use OCR — Reconhecer texto.'
            source=self.book.split_page(self.index)[0] if adapted else self.index
            record=getattr(self.book,'ocr_records',{}).get(source)
            if record:note+=f"\nPontuação OCR: {record['confidence']:.0f}/100. Confira no original."
            self.pdf_mode_note.setText(note)
        self.bookmark.setEnabled(total > 0)
        self.jump.setEnabled(total > 0)
        self.refresh_marks()
        if hasattr(self,'page_slider'):
            self.page_slider.blockSignals(True)
            self.page_slider.setRange(1,max(1,total))
            if not self.page_slider.isSliderDown():
                self.page_slider.setValue(self.index+1 if total else 1)
                position=f'Página {self.index+1} / {total}' if total else 'Página — / —'
                if isinstance(self.book,PdfReflowBook):
                    position+=f'\nOriginal: {self.book.split_page(self.index)[0]+1} / {self.book.source_count}'
                if isinstance(self.book, PdfReflowBook) and self.book.loading:
                    position = f'Página {self.index+1} · carregando…\n{len(self.book.chapters)} / {self.book.source_count} originais'
                self.page_position.setText(position)
            self.page_slider.setEnabled(total>0)
            self.page_slider.blockSignals(False)
            self.reader_buttons['filters'].setEnabled(total>0)
            self.quick_buttons['filters'].setEnabled(total>0)
            self.reader_buttons['zoom'].setEnabled(total>0)
            self.appearance_button.setEnabled(isinstance(self.book, TEXT_BOOKS))
            scale = self.scale
            if self.continuous and self.flow.widths:
                scale = self.flow.widths[self.index] / self.flow.sizes[self.index][0]
            for percent, action in self.zoom_presets.items():
                action.setChecked(bool(total) and not self.fit and not self.width_fit
                                  and abs(scale * 100 - percent) < 0.5)
        if total:
            label = (f"Páginas {indices[0] + 1}–{indices[-1] + 1}" if len(indices) > 1
                     else f"Página {self.index + 1}")
            scale = self.scale
            if self.continuous and self.flow.widths:
                scale = self.flow.widths[self.index] / self.flow.sizes[self.index][0]
                label += ' · contínuo'
            effect = (READING_THEMES[self.library.appearance(self.current_path)[0]]
                      if isinstance(self.book, TEXT_BOOKS) and self.filter_mode == 'original' else FILTERS[self.filter_mode])
            if self.filter_mode != 'original':
                effect += f' {self.filter_strength}%'
            cloud_note = ''
            remote = getattr(self, '_active_remote_document', None)
            if remote is not None and remote.reader is not None:
                cloud_note = f' | Nuvem: {remote.reader.stats.transferred / 1048576:.1f} MiB'
            if adapted and self.book.loading:
                total = f'{total} preparadas'
            self.counter.setText(f"{label} de {total}   |   Zoom: {scale:.0%}   |   {effect}{cloud_note}   ")
        else:
            self.counter.setText("Nenhum arquivo aberto   ")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'quick_rail'):
            if event.size().width() < 900 <= event.oldSize().width():
                self.reader_sidebar.hide()
            self._sync_rail()
        if self.continuous and (self.fit or self.width_fit):
            QTimer.singleShot(0, self.render)

    def reset_pdf_state(self):
        self.selection_popup.hide()
        self.annotations_list.clear()
        self.annotation_filter.clear()
        self.annotation_type.setCurrentIndex(0)
        self.close_search()
        if self.search_model is not None:
            self.search_model.setDocument(self.empty_search_document)
        self.selection = None
        self.selection_start = None
        self.dragging_text = False
        self.annotation_rows = []
        self.page_regions = []

    @measured
    def closeEvent(self, event):
        if self._opening or getattr(self, '_reflowing', False):
            event.ignore()
            return
        if hasattr(self, 'translation_dock') and self.translation_dock.is_working():
            self.translation_dock.cancel_task()
            QMessageBox.information(self, 'Tradução em andamento',
                'A tradução está sendo concluída ou cancelada. Feche o Reader após ela terminar.')
            event.ignore()
            return
        if getattr(self,'_ocr_running',False):
            event.ignore()
            return
        self._remote_page_timer.stop()
        self._fit_timer.stop()
        self.save_progress()
        self._sessions.close()
        self.closed = True
        if hasattr(self,'home'):
            self.home.stop_scans()
        self.reset_pdf_state()
        self.flow.detach()
        if self.book is not None:
            self.book.close()
        self.book = None
        self._active_remote_document = None
        self.original = QPixmap()
        self.page.clear()
        self.library.db.close()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    font = app.font()
    font.setFamilies(["Manrope", "Segoe UI Variable", "Segoe UI", font.family()])
    app.setFont(font)
    app.setApplicationName("CMX")
    try:
        window = Reader()
    except Exception as error:
        QMessageBox.critical(None, "CMX — Não foi possível iniciar", failure('CMX-STARTUP-001', error))
        sys.exit(1)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()


def __getattr__(name):
    # Preserve explicit imports from the legacy controller.
    if name in ('find_tesseract', 'tesseract_languages', 'ocr_page_numbers',
                'parse_ocr_tsv', 'OcrPageText', 'OcrPdfDocument', 'ocr_rawdict',
                'run_ocr_process'):
        from .formats import ocr
        return getattr(ocr, name)
    raise AttributeError(name)
