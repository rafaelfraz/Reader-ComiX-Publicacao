"""Exercise the real Qt widgets with isolated settings, outside the import stubs."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from importlib.util import find_spec


class EstanteTests(unittest.TestCase):
    @unittest.skipUnless(find_spec("PySide6"), "Requires Qt")
    def test_responsive_reader(self):
        script = """
from PySide6.QtWidgets import QApplication, QFrame
from PySide6.QtCore import QSettings
from reader_comix.legacy_app import Reader
from reader_comix.ui.theme import brand_colors
import sys
from pathlib import Path

app = QApplication([])
QSettings.setDefaultFormat(QSettings.Format.IniFormat)
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, sys.argv[1])
assert brand_colors() == ('#191919', '#eeba2b')
reader = Reader(str(Path(sys.argv[1]) / 'reader.db'))
reader.showNormal()
reader.resize(1366, 768)
app.processEvents()
assert reader.home.details.isVisible()
assert reader.home.details.x() > reader.home.grid.x()
reader.resize(850, 620)
app.processEvents()
assert reader.home.details.isHidden(), (reader.size(), reader.home.size(), reader.minimumSize())
reader.screens.setCurrentWidget(reader.reading_screen)
assert reader.quick_rail.isHidden()
reader.resize(1366, 768)
app.processEvents()
assert reader.quick_rail.isVisible()
assert reader.page_slider.parentWidget().objectName() == 'dock'
reader.sidebar_toggle.click()
assert reader.reader_sidebar.isVisible()
reader.resize(850, 620)
app.processEvents()
assert reader.reader_sidebar.isHidden()
reader.close()
"""
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run([sys.executable, "-c", script, folder],
                           cwd=Path(__file__).resolve().parents[1],
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen"),
                           check=True, timeout=45)
