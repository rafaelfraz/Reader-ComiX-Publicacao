"""Check real cover icons, folder navigation and partial refresh in isolated Qt."""
import os
import subprocess
import sys
import unittest


class ShelfTests(unittest.TestCase):
    def test_shelf(self):
        subprocess.run([sys.executable, '-m', 'tests.test_shelf004'], check=True,
                       env=dict(os.environ, QT_QPA_PLATFORM='offscreen'), timeout=30)


if __name__ == '__main__':
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from PySide6.QtCore import Qt, QSettings
    from PySide6.QtGui import QPixmap, QColor
    from PySide6.QtWidgets import QApplication
    from reader_comix.legacy_app import Reader

    app = QApplication([])
    with TemporaryDirectory() as tmp:
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, tmp)
        root = Path(tmp).resolve()
        window = Reader(root/'library.db')
        h = window.home
        h.loader.stop()
        h.poll.stop()
        folder = root/'Série'
        folder.mkdir()
        h.folder, h.current_dir = str(root), root
        h.directories = [folder]
        h.files = [str(folder/f'Livro_{i}.cbz') for i in range(80)]
        for color in ('red','blue'):
            pix = QPixmap(20,30)
            pix.fill(QColor(color))
            assert pix.save(str(root/(color+'.png')))
        h._covers = {path:dict(cover=str(root/'red.png'), error='') for path in h.files}
        h.populate()
        h.open_selected()
        model = h.grid.model()
        assert h.current_dir == folder and model.rowCount() == 81
        assert len(model.icons) < 10
        role = Qt.ItemDataRole.DecorationRole
        for i in range(80):
            assert not model.index(i).data(role).isNull()
        assert len(model.icons) == 64
        h.grid.setCurrentIndex(model.index(79))
        h._persist_cover(h.files[-1], 'new', str(root/'blue.png'), '')
        assert h.grid.currentIndex().row() == 79
        assert h.preview.pixmap().toImage().pixelColor(1,1) == QColor('blue')
        h.go_up()
        h.search.setText('Livro_79')
        assert model.rowCount() == 2
        h.search.setText('nenhum')
        assert model.rowCount() == 1 and model.index(0).data(h.ROLE_KIND) == 'add'
        assert not h.open_button.isEnabled()
        window.close()
