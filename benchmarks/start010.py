"""Measure a real Qt startup and offline first uses in a fresh profile."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter as now

import psutil


def main():
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    with TemporaryDirectory() as td:
        root = Path(td)
        os.environ['LOCALAPPDATA'] = td
        proc = psutil.Process()
        start = now()
        from reader_comix.legacy_app import Reader
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        imported = now()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, td)
        app = QApplication([])
        w = Reader(root/'test.sqlite')
        w.show()
        app.processEvents()
        assert w.isVisible()
        metrics = dict(start_ms=(now()-start)*1000, import_ms=(imported-start)*1000,
                       idle_rss_bytes=proc.memory_info().rss, modules=len(sys.modules))
        metrics['qt_pdf_at_start'] = int('PySide6.QtPdf' in sys.modules)
        metrics['translation_at_start'] = int('reader_comix.ui.translation_panel' in sys.modules)
        print('MODULES', sorted(m for m in sys.modules if m.startswith('reader_comix.')))
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QPdfWriter, QPainter
        from PySide6.QtWidgets import QDialog
        from zipfile import ZipFile

        if sys.platform == 'win32':
            # The offscreen plugin can have no system fonts registered.
            from PySide6.QtGui import QFontDatabase, QFont
            if 'Arial' not in QFontDatabase.families():
                QFontDatabase.addApplicationFont(str(Path(os.environ['WINDIR'])/'Fonts'/'arial.ttf'))
        pdf = root/'test.pdf'
        writer = QPdfWriter(str(pdf))
        painter = QPainter(writer)
        if sys.platform == 'win32':
            painter.setFont(QFont('Arial', 12))
        painter.drawText(500, 500, 'A page with selectable text for the offline test.')
        painter.end()
        del painter, writer
        epub = root/'test.epub'
        with ZipFile(epub, 'w') as z:
            z.writestr('mimetype', 'application/epub+zip')
            z.writestr('META-INF/container.xml', '<container><rootfiles><rootfile full-path="EPUB/content.opf"/></rootfiles></container>')
            z.writestr('EPUB/content.opf', '<package><metadata><title>Teste</title></metadata><manifest><item id="c" href="chapter.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="c"/></spine></package>')
            z.writestr('EPUB/chapter.xhtml', '<html><body><p>Teste</p></body></html>')

        def measure(name, action):
            start = now()
            action()
            app.processEvents()
            metrics[name+'_ms'] = (now()-start)*1000

        from PySide6.QtGui import QImage
        png = root/'test.png'
        image = QImage(350, 500, QImage.Format.Format_RGB32)
        image.fill(0xff112233)
        assert image.save(str(png))
        cbz = root/'test.cbz'
        with ZipFile(cbz, 'w') as z:
            z.write(png, 'page.png')
        measure('first_cbz', lambda: w.open_book(str(cbz)))
        assert type(w.book).__name__ == 'ComicArchive'
        measure('first_pdf', lambda: w.open_book(str(pdf)))
        assert type(w.book).__name__ == 'PdfBook' and len(w.book.pages) == 1
        def search():
            w.search_pdf()
            w.find_field.setText('selectable')
            w.start_pdf_search()
            deadline = now()+3
            while w.search_timer.isActive() and now() < deadline:
                app.processEvents()
            assert w.search_hits
        measure('first_pdf_search', search)
        w.close_search()
        measure('first_translation_panel', w.show_translation_panel)
        assert w.translation_dock.isVisible()
        w.translation_dock.hide()
        dialogs = []

        def dismiss():
            dialog = app.activeModalWidget()
            if isinstance(dialog, QDialog):
                dialogs.append(dialog.windowTitle())
                dialog.reject()

        QTimer.singleShot(0, dismiss)
        measure('first_ocr_dialog', w.show_ocr_dialog)
        assert dialogs and 'OCR' in dialogs[0], dialogs
        measure('first_epub', lambda: w.open_book(str(epub)))
        assert type(w.book).__name__ == 'EpubBook' and w.book.pages
        QTimer.singleShot(0, dismiss)
        measure('first_drive_dialog', w.open_drive)
        assert len(dialogs) == 2 and 'Drive' in dialogs[1]
        metrics['final_rss_bytes'] = proc.memory_info().rss
        w.close()
        from PySide6.QtCore import QCoreApplication, QEvent
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
        print('BENCH_METRICS '+json.dumps(metrics))


if __name__ == '__main__':
    main()
