"""Verify the continuous-view cache policy without requiring a GUI runtime."""
import ast
import unittest
from pathlib import Path


class Image:
    def __init__(self, width, height):
        self.w = width
        self.h = height

    def width(self):
        return self.w

    def height(self):
        return self.h


class ViewerCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path(__file__).resolve().parents[1] / 'reader_comix/ui/widgets.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        view = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'ContinuousView')
        fn = next(n for n in view.body if isinstance(n, ast.FunctionDef) and n.name == 'enforce_cache_budget')
        module = ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[]))
        scope = {}
        exec(compile(module, '<isolated_cache_policy>', 'exec'), scope)
        cls.enforce = staticmethod(scope['enforce_cache_budget'])

    def make_viewer(self):
        class Fake:
            cache_limit_bytes = 128 * 1024 * 1024
            skipped_prefetch = set()
            def center_page_index(self):
                return 2
        viewer = Fake()
        viewer.cache = {i: Image(1500, 10000) for i in range(4)}
        viewer.skipped_prefetch = set()
        return viewer

    def test_visible_pages_are_never_evicted(self):
        viewer = self.make_viewer()
        self.enforce(viewer, {2, 3})
        self.assertEqual(set(viewer.cache), {2, 3})
        self.assertEqual(viewer.skipped_prefetch, {0, 1})

    def test_cache_within_budget_does_not_evict(self):
        viewer = self.make_viewer()
        viewer.cache = {0: Image(1000, 1000), 1: Image(1000, 1000)}
        self.enforce(viewer, {0})
        self.assertEqual(set(viewer.cache), {0, 1})
        self.assertEqual(viewer.skipped_prefetch, set())


if __name__ == '__main__':
    unittest.main()
