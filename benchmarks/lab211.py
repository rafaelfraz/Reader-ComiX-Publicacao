"""Run a standalone test window with a dedicated library and settings."""
import os
import sys
from pathlib import Path
lab = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ['LOCALAPPDATA'] = str(lab)
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from reader_comix.legacy_app import Reader
QSettings.setDefaultFormat(QSettings.Format.IniFormat)
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(lab))
app = QApplication([])
window = Reader(lab / 'test.sqlite3')
window.show()
window.open_book(str(lab / 'large003.cbz'))
sys.exit(app.exec())
