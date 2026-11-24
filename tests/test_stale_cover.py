"""Verify that obsolete cover jobs cannot replace the current library state."""
import ast
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace


class StaleCoverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / 'reader_comix/ui/home.py'
        tree = ast.parse(path.read_text(encoding='utf-8'))
        home = next(node for node in tree.body
                    if isinstance(node, ast.ClassDef) and node.name == 'LibraryHome')
        fn = next(node for node in home.body
                  if isinstance(node, ast.FunctionDef) and node.name == '_cover_completed')
        fn.decorator_list = []
        compiled = ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[]))
        scope = {'Path': Path, 'hashlib': hashlib, 'os': os}
        exec(compile(compiled, '<isolated_cover_callback>', 'exec'), scope)
        cls.callback = staticmethod(scope['_cover_completed'])

    def get_home(self, document, cache_dir):
        class Home:
            def isVisible(self): return True
            def _persist_cover(self, *args): self.writes.append(args)
        home = Home()
        home._generation = 2
        home._worker_active = True
        home.files = [str(document)]
        home.queue = []
        home.reader = SimpleNamespace(closed=False)
        home.cache_dir = cache_dir
        home.writes = []
        return home

    def test_old_generation_is_discarded_and_temporary_removed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            document = root / 'book.cbz'
            document.write_bytes(b'test')
            temp = root / 'temp.tmp.png'
            temp.write_bytes(b'thumb')
            home = self.get_home(document, root)
            self.callback(home, 1, str(document), 'stale', str(temp), '', 20)
            self.assertFalse(home._worker_active)
            self.assertFalse(temp.exists())
            self.assertEqual(home.writes, [])

    def test_changed_file_is_discarded_even_same_generation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            document = root / 'book.cbz'
            document.write_bytes(b'test')
            temp = root / 'temp.tmp.png'
            temp.write_bytes(b'thumb')
            home = self.get_home(document, root)
            self.callback(home, 2, str(document), 'incorrect-stamp', str(temp), '', 20)
            self.assertFalse(temp.exists())
            self.assertEqual(home.writes, [])


if __name__ == '__main__': unittest.main()
