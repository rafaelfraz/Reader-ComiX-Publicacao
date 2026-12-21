"""Exercise a real PDF and the Qt event filter in an isolated process."""
import os
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from tests.isolation import run_python


class Reader210Tests(unittest.TestCase):
    @unittest.skipUnless(find_spec('PySide6'), 'Requires Qt')
    def test_markers_zoom_and_ocr(self):
        script = """
from pathlib import Path
import sys
from unittest.mock import patch
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QInputDialog
from PySide6.QtCore import Qt, QPoint, QPointF
from PySide6.QtGui import QWheelEvent
from reader_comix.legacy_app import Reader

app = QApplication([])
r = Reader(str(Path(sys.argv[1]) / 'state.db'))
r.show()
r.open_book(str(Path('samples/PDF_traducao_teste.pdf').resolve()))
app.processEvents()
assert r.book
db, path = r.library, r.current_path
db.toggle_mark(path, 0)
db.add_highlight(path, 0, 'Trecho', [[10,10,20,20]], comment='Nota')
r.refresh_annotations()
assert not hasattr(r, 'sidebar_highlights')
assert r.sidebar_marks.count() == r.marks_list.count() == 2
marked = r.sidebar_marks.item(1)
key = marked.data(Qt.ItemDataRole.UserRole + 1)
assert key < 0
with patch.object(r, 'goto_annotation') as jump:
    r.goto_bookmark(marked)
    jump.assert_called_once_with(-key)
with patch.object(QInputDialog, 'getText', return_value=('Nome novo', True)):
    r.rename_bookmark_by_id(key)
assert 'Nome novo' in r.sidebar_marks.item(1).text()
assert db.highlights(path)[0]['text'] == 'Trecho'
r.delete_mark_by_id(key)
assert r.sidebar_marks.count() == 1
assert db.highlights(path)[0]['comment'] == 'Nota'
assert db.marks(path) == [0]
db.set_text_mark(path, 0, 'Segundo', 'Mesmo trecho', [[30,30,40,40]])
db.add_highlight(path, 0, 'Mesmo trecho', [[30,30,40,40]])
r.refresh_annotations()
assert r.sidebar_marks.count() == 2
paired = next(row for row in r.unified_marks() if row.get('paired_id'))
assert paired['name'] == 'Segundo'
r.delete_mark_by_id(paired['id'])
assert len(db.named_marks(path)) == 1 and len(db.highlights(path)) == 1
r.wheel_zoom_action.blockSignals(True)
r.wheel_zoom_action.setChecked(False)
r.set_zoom(1.0)
for delta, target in [(120,1.03),(-120,1.0)]:
    event = QWheelEvent(QPointF(50,50), QPointF(50,50), QPoint(), QPoint(0,delta),
        Qt.MouseButton.NoButton, Qt.KeyboardModifier.ControlModifier,
        Qt.ScrollPhase.ScrollUpdate, False)
    QApplication.sendEvent(r.scroll.viewport(), event)
    assert abs(r.scale-target)<0.0001, r.scale
def inspect(dialog):
    assert any('https://github.com/tesseract-ocr/tesseract/releases' in label.text()
               and label.openExternalLinks() for label in dialog.findChildren(QLabel))
    return QDialog.DialogCode.Rejected
with patch.object(QDialog, 'exec', inspect):
    r.show_ocr_dialog()
r.close()
"""
        with tempfile.TemporaryDirectory() as folder:
            run_python([sys.executable, '-c', script, folder], qt=True, check=True,
                           cwd=Path(__file__).resolve().parents[1], timeout=50,
                           env=dict(os.environ, QT_QPA_PLATFORM='offscreen'))
