"""Release 2 / Stage 5 policies run without a Qt installation."""
import ast
import hashlib
import json
import unittest
from pathlib import Path
from zipfile import ZipFile

from reader_comix.reading.controls import (
    wheel_zoom, visible_reader_tiles, visible_filter_modes, same_highlight)
from reader_comix.storage.library import Library, StorageRuntime
import tempfile

ROOT = Path(__file__).resolve().parents[1]


class StageFivePolicyTests(unittest.TestCase):
    def test_comic_filters_hide_vivid_and_dark(self):
        self.assertEqual(visible_filter_modes(False), ('original', 'bw', 'sepia', 'sharp'))

    def test_text_filters_hide_vivid(self):
        self.assertNotIn('vivid', visible_filter_modes(True))
        self.assertIn('dark', visible_filter_modes(True))

    def test_comics_keep_comic_navigation(self):
        tools = visible_reader_tiles(False)
        self.assertIn('rtl', tools)
        self.assertIn('continuous', tools)

    def test_text_sidebar_removes_manga_and_continuous(self):
        tools = visible_reader_tiles(True)
        self.assertNotIn('rtl', tools)
        self.assertNotIn('continuous', tools)
        self.assertIn('bookmark', tools)

    def test_wheel_adds_three_percentage_points(self):
        self.assertEqual(wheel_zoom(.5,1),.53)
        self.assertEqual(wheel_zoom(.5,-1),.47)
        self.assertEqual(wheel_zoom(1.3,2),1.36)

    def test_wheel_respects_safety_bounds(self):
        self.assertEqual(wheel_zoom(.1,-5),.1)
        self.assertEqual(wheel_zoom(3.99,5),4.0)

    def test_same_highlight_by_position(self):
        fragment=(3,'Testando destaque',[[10,15,50,12]])
        rows=[dict(id=1,kind='highlight',page=3,text='Testando destaque',
                   anchor=None,rectangles=json.dumps([[10.4,14.8,49.5,12.2]]))]
        self.assertEqual(same_highlight(fragment,None,rows)['id'],1)

    def test_same_highlight_by_epub_anchor(self):
        anchor={'href':'one.xhtml','position':100,'end':120}
        row=dict(id=2,kind='highlight',page=4,text='Selected',
                 anchor=json.dumps(anchor),rectangles='[]')
        self.assertEqual(same_highlight((9,'Selected',[[1,2,3,4]]),anchor,[row])['id'],2)

    def test_different_selection_never_removes_overlapping_mark(self):
        row=dict(id=1,kind='highlight',page=3,text='Another word',
                 anchor=None,rectangles='[[10,15,50,12]]')
        self.assertIsNone(same_highlight((3,'Testando destaque',[[10,15,50,12]]),None,[row]))

    def test_existing_comment_annotation_is_not_removed(self):
        row=dict(id=1,kind='comment',page=3,text='Testando destaque',
                 anchor=None,rectangles='[[10,15,50,12]]')
        self.assertIsNone(same_highlight((3,'Testando destaque',[[10,15,50,12]]),None,[row]))

    def test_new_slider_is_from_one_to_one_hundred_and_throttled(self):
        src=(ROOT/'reader_comix/legacy_app.py').read_text(encoding='utf8')
        self.assertIn('self.strength_slider.setRange(1, 100)',src)
        self.assertIn('self.strength_timer.setInterval(130)',src)
        self.assertNotIn('Intensidade do filtro…',src)

    def test_pdf_original_by_default_and_explicit_reflow_supported(self):
        source=(ROOT/'reader_comix/legacy_app.py').read_text(encoding='utf8')
        self.assertIn('desired = bool(pdf_adaptive) if pdf_adaptive is not None else False', source)
        # The live dispatch contract is also tested by Lifecycle.test_modes.
        self.assertIn('candidate = PdfReflowBook(', source)
        self.assertIn('candidate = open_document(path, preparing, records)', source)
        self.assertIn("'READER_COMIX_DEBUG_OPEN'",source)

    def test_title_identifies_release_two_not_release_one(self):
        for file in (ROOT/'reader_comix/legacy_app.py',ROOT/'reader_comix/ui/home.py'):
            self.assertNotIn('v09.1',file.read_text(encoding='utf8'))

    def test_continuous_transition_uses_linear_motion(self):
        src=(ROOT/'reader_comix/ui/widgets.py').read_text(encoding='utf8')
        self.assertIn('self.animation.setEasingCurve(QEasingCurve.Type.Linear)',src)
        self.assertIn('max(70, min(210, round(distance / 2.8)))',src)

    def test_stage_four_rollback_unchanged(self):
        from io import BytesIO
        from tests.baseline_archive import prior_archive
        with ZipFile(BytesIO(prior_archive('4'))) as stage4:
            original=stage4.read('Reader_ComiX_Release2_Etapa4/reader_comix/legacy_app.py')
            self.assertGreater(len(original),100000)
            self.assertIn(b'class Reader(QMainWindow)',original)
            self.assertIsNone(stage4.testzip())


if __name__=='__main__':
    unittest.main()
