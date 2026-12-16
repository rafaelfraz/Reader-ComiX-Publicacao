"""Run with the installed runtime and the repository as working directory."""
from pathlib import Path
from PySide6.QtWidgets import QApplication
from reader_comix.formats.openers import open_document

app = QApplication([])
for filename in ('PDF_traducao_teste.pdf', 'EPUB_multilingue_teste.epub', 'CBZ_drive_remoto_PR2_4.cbz'):
    book = open_document(Path('samples') / filename)
    try:
        if not book.pages or book.pixmap(0).isNull():
            raise RuntimeError(f'Não foi possível renderizar {filename}')
    finally:
        book.close()
