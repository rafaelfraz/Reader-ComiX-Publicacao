import os
import sys
import unittest
from unittest.mock import patch
from reader_comix.reading.page_queue import planner, python_next


class PageQueueTests(unittest.TestCase):
    def test_priority(self):
        for blocked, idle, expected in [
            ([2], False, 3), ([2, 3], False, None), ([2, 3], True, 4),
            ([2, 3, 4], True, 1), ([1, 2, 3, 4], True, None)
        ]:
            self.assertEqual(planner()(2, 3, 5, blocked, idle), expected)

    def test_missing_extension(self):
        with patch.dict(os.environ, CMX_SESSION_BACKEND='rust'), patch.dict(sys.modules, _cmx_sessions=None):
            self.assertIs(planner(), python_next)

    def test_parity(self):
        try:
            from _cmx_sessions import next_page
        except ImportError:
            self.skipTest('optional extension unavailable')
        for a in range(5):
            for b in range(a, 5):
                for mask in range(32):
                    for idle in (False, True):
                        args = a, b, 5, [i for i in range(5) if mask & (1 << i)], idle
                        self.assertEqual(next_page(*args), python_next(*args))

    def test_detach_during_decode(self):
        from PySide6.QtWidgets import QApplication
        from reader_comix.ui.widgets import ContinuousView
        app = QApplication.instance() or QApplication([])
        view = ContinuousView()
        view.show()
        class Book:
            pages = range(3)
        def decode(index):
            view.detach()
            return None, (100, 100)
        try:
            view.attach(Book(), 0, 0, 'width', 1)
            view._raster = decode
            view.load_nearby()
            self.assertIsNone(view.book)
            self.assertFalse(view.errors or view.cache or view.loader.isActive())
        finally:
            view.close()
