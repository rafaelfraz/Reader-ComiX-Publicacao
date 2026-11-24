"""Regression for the Windows cloud-open crash in Passo 4.

The GUI entry point requires PySide6, which is not installed on the builder.
A precise AST contract verifies the original omission cannot recur, while
pure-Python tests validate the preflight target root and marker behavior.
"""
import ast
import tempfile
import unittest
from pathlib import Path

from reader_comix.cloud.drive import DriveEntry
from reader_comix.cloud.remote import prepare_remote_document
from tests.test_pr2_step4_remote import FakeService


class RemoteOpenParameterRegression(unittest.TestCase):
    def test_remote_ui_passes_cache_root_explicitly(self):
        source = (Path(__file__).resolve().parents[1] /
                  'reader_comix/ui/drive_dialog.py').read_text(encoding='utf8')
        tree = ast.parse(source)
        activate = next(node for cls in tree.body
                        if isinstance(cls, ast.ClassDef) and cls.name == 'DriveDialog'
                        for node in cls.body if isinstance(node, ast.FunctionDef)
                        and node.name == 'activate')
        remote_calls = [node for node in ast.walk(activate)
                        if isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Attribute)
                        and node.func.attr == '_run'
                        and node.args and isinstance(node.args[0], ast.Constant)
                        and node.args[0].value == 'remote']
        self.assertEqual(len(remote_calls), 1)
        keyword = {k.arg:k.value for k in remote_calls[0].keywords}
        self.assertIn('cache_root', keyword)
        self.assertIsInstance(keyword['cache_root'], ast.Attribute)
        self.assertEqual(keyword['cache_root'].attr, 'cache_root')
        self.assertIsInstance(keyword['cache_root'].value, ast.Name)
        self.assertEqual(keyword['cache_root'].value.id, 'self')

    def test_missing_path_gives_explicit_drive_error(self):
        source = (Path(__file__).resolve().parents[1] /
                  'reader_comix/ui/drive_dialog.py').read_text(encoding='utf8')
        self.assertIn("if self.cache_root is None:", source)
        self.assertIn("pasta de referência da leitura remota não foi informada", source)

    def test_preflight_opens_marker_in_expected_parent(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            offline_cache_root = path / 'google_drive_cache'
            item = DriveEntry('abcdefG123', 'teste.cbz','application/zip', 'v1', 1331)
            service = FakeService(bytes(1331), item.name,'.cbz')
            remote = prepare_remote_document(service, item, offline_cache_root.parent)
            self.assertTrue(remote.marker.exists())
            self.assertEqual(remote.marker.parent.parent.parent, offline_cache_root.parent)
            self.assertFalse((offline_cache_root / item.id / 'documento.cbz').exists())

if __name__ == '__main__':
    unittest.main()
