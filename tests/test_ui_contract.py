"""Release 2 / Etapa 2C — prove mechanical extraction preserves GUI source.

The GUI import smoke uses fake Qt modules ONLY because PySide6 is not installed
in the build environment. It does not replace actual Windows UI testing.
"""
import ast
import hashlib
import sys
import unittest
from pathlib import Path
from tests.baseline_archive import baseline
from tests.isolation import run_python

ROOT = Path(__file__).resolve().parents[1]
CURRENT = ROOT / "reader_comix"
PREVIOUS = "baseline_etapa2/reader_comix"

MOVED = {
    "ui/home.py": {"CoverDelegate"},
    "ui/widgets.py": {"SelectionPopup", "PageLabel"},
    "ui/theme.py": {"brand_colors", "interface_stylesheet", "reader_icon",
                    "BRAND_LOGO", "HIGHLIGHT_COLORS"},
}


def definitions(source):
    """Get top-level classes, functions, and single-name assignment nodes."""
    result = {}
    for node in ast.parse(source).body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)):
            result[node.name] = node
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else (node.target,)
            for target in targets:
                if isinstance(target, ast.Name):
                    result[target.id] = node
    return result


class UiExtractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old_source = baseline(PREVIOUS + "/legacy_app.py").decode("utf-8")
        cls.new_source = (CURRENT / "legacy_app.py").read_text(encoding="utf-8")
        cls.old = definitions(cls.old_source)
        cls.new = definitions(cls.new_source)

    def test_preserved_definitions_and_estante_changes(self):
        for module, names in MOVED.items():
            exported = definitions((CURRENT / module).read_text(encoding="utf-8"))
            for name in names:
                with self.subTest(name=name):
                    self.assertIn(name, exported)
                    self.assertNotIn(name, self.new)
                    if name in {'CoverDelegate', 'brand_colors', 'reader_icon', 'interface_stylesheet'}:
                        # The Estante redesign replaces these visuals, preserving signatures.
                        if isinstance(exported[name], ast.FunctionDef):
                            self.assertEqual(ast.dump(self.old[name].args), ast.dump(exported[name].args))
                        else:
                            self.assertTrue({'paint', 'sizeHint'} <= {m.name for m in exported[name].body if isinstance(m, ast.FunctionDef)})
                        continue
                    self.assertEqual(
                        ast.dump(self.old[name], include_attributes=False),
                        ast.dump(exported[name], include_attributes=False),
                        f"Source code for {name} was changed during extraction",
                    )

    def test_home_was_intentionally_updated_with_cover_optimizations(self):
        optimized = definitions((CURRENT / "ui/home.py").read_text(encoding="utf-8"))
        self.assertIn("LibraryHome", optimized)
        self.assertNotEqual(ast.dump(self.old["LibraryHome"], include_attributes=False),
                            ast.dump(optimized["LibraryHome"], include_attributes=False))
        self.assertIn("_cover_completed", [n.name for n in optimized["LibraryHome"].body
                                          if isinstance(n, ast.FunctionDef)])
        viewer = definitions((CURRENT / "ui/widgets.py").read_text(encoding="utf-8"))
        self.assertIn("ContinuousView", viewer)
        self.assertIn("enforce_cache_budget", [n.name for n in viewer["ContinuousView"].body
                                               if isinstance(n, ast.FunctionDef)])

    def test_existing_controller_methods_outside_stage5_unchanged(self):
        # Stage 5 intentionally edits GUI methods. Guard the remaining methods
        # against accidental modifications relative to validated Stage 4.
        with __import__('zipfile').ZipFile(__import__('io').BytesIO(__import__('tests.baseline_archive',fromlist=['prior_archive']).prior_archive('4'))) as archive:
            old = ast.parse(archive.read(
                'Reader_ComiX_Release2_Etapa4/reader_comix/legacy_app.py').decode('utf8'))
        old_reader = next(n for n in old.body if isinstance(n, ast.ClassDef) and n.name == 'Reader')
        new_reader = self.new['Reader']
        old_methods = {n.name: n for n in old_reader.body if isinstance(n, ast.FunctionDef)}
        new_methods = {n.name: n for n in new_reader.body if isinstance(n, ast.FunctionDef)}
        intentional = {'__init__', 'make_reader_sidebar', 'make_image_menu',
            'set_filter', 'handle_reader_wheel', 'make_wasd_shortcuts',
            'highlight_selection', 'refresh_marks', 'open_book',
            'update_controls', 'show_home', 'remove_selected',
            'show_navigation_help', 'paint_annotations',
            'choose_filter_strength', 'make_annotations_panel',
            'refresh_annotations', 'delete_selected_mark', 'rename_bookmark',
            'remove_selected_highlight', 'make_library_panel',
            'transform_page', 'load_display', 'show_appearance',
            'closeEvent', 'run_pdf_ocr', 'toggle_reader_sidebar', 'resizeEvent', 'render',
            'show_ocr_dialog', 'bookmark_selection', 'goto_bookmark'}
        # PERF-008 paginates titles and PERF-010 initializes PDF search lazily.
        # Guard signatures here and exercise behavior in test_sql008/test_start010.
        changed = {'make_pdf_menu', 'close_search', 'start_pdf_search',
                   'refresh_library', 'reset_pdf_state'}
        # Progressive PDF and pause/resume change these implementations.
        # Guard signatures here; test_pdf005_ui and test_pdf011_sessions exercise behavior.
        changed.update({'apply_appearance','scan_search_page','set_continuous','move','changeEvent'})
        # RC-012 observes the paged viewport; behavioral coverage in test_rc012_fit.
        changed.update({'eventFilter', 'make_reading_menu'})
        # RC-013 sanitizes export/storage/config/appearance preset/locator
        # messages without changing signatures; covered by test_rc013_status.
        changed.update({'export_page', 'storage_write', 'apply_configuration',
                        'locate_sevenzip'})
        for name in changed:
            self.assertEqual(ast.dump(old_methods[name].args), ast.dump(new_methods[name].args))
        intentional.update(changed)
        self.assertTrue(intentional <= set(old_methods))
        for name, node in old_methods.items():
            if name not in intentional:
                with self.subTest(method=name):
                    self.assertIn(name, new_methods)
                    self.assertEqual(ast.dump(node, include_attributes=False),
                                     ast.dump(new_methods[name], include_attributes=False))

    def test_historic_interface_and_reader_methods_are_preserved(self):
        for name in ("LibraryHome", "ContinuousView", "SelectionPopup", "PageLabel"):
            self.assertIn(name, self.old)
        self.assertIn("from .ui.home import CoverDelegate, LibraryHome", self.new_source)
        self.assertIn("from .ui.widgets import SelectionPopup, PageLabel, ContinuousView", self.new_source)
        self.assertIn("def main():", self.new_source)

    def test_ui_modules_do_not_depend_on_legacy_controller(self):
        for module in MOVED:
            tree = ast.parse((CURRENT / module).read_text(encoding="utf-8"))
            imported = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
            self.assertTrue(all(n is None or "legacy_app" not in n for n in imported))
            self.assertTrue(all(n is None or n != "reader_comix" for n in imported))

    def test_ui_imports_resolve_using_stubs(self):
        script = r'''
import sys
import types
class Meta(type):
    def __getattr__(cls, name): return Placeholder()
class Stub(metaclass=Meta):
    def __init__(self, *args, **kw): pass
class Placeholder:
    def __getattr__(self, name): return self
    def __call__(self, *args, **kw): return self
    def __or__(self, other): return self
    def __ror__(self, other): return self
qt = types.ModuleType("PySide6")
for name in ("QtCore", "QtGui", "QtWidgets"):
    module = types.ModuleType("PySide6."+name)
    def get(symbol):
        if symbol == "Qt": return Placeholder()
        if symbol == "Signal": return lambda *args, **kwargs: Placeholder()
        if symbol == "Slot": return lambda *a, **kw: lambda fn: fn
        return Stub
    module.__getattr__ = get
    sys.modules[module.__name__] = module
sys.modules["PySide6"] = qt

import reader_comix.legacy_app as app
from reader_comix.ui import home, widgets, theme
from reader_comix.formats import openers
assert app.LibraryHome is home.LibraryHome
assert app.CoverDelegate is home.CoverDelegate
assert app.SelectionPopup is widgets.SelectionPopup
assert app.PageLabel is widgets.PageLabel
assert app.ContinuousView is widgets.ContinuousView
assert app.interface_stylesheet is theme.interface_stylesheet
assert app.brand_colors is theme.brand_colors
assert app.reader_icon is theme.reader_icon
assert app.HIGHLIGHT_COLORS is theme.HIGHLIGHT_COLORS
assert app.BRAND_LOGO is theme.BRAND_LOGO
assert home.open_document is openers.open_document
assert widgets.TEXT_BOOKS is openers.TEXT_BOOKS
assert issubclass(app.Reader, Stub)
'''
        result = run_python([sys.executable, "-c", script], cwd=ROOT,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_stage_2_backup_integrity(self):
        filenames = ["main.py", "reader_comix/legacy_app.py",
                     "reader_comix/formats/openers.py", "reader_comix/storage/library.py",
                     "requirements.txt", "requirements-optional.txt"]
        for rel in filenames:
            with self.subTest(file=rel):
                reference = baseline("baseline_etapa2/" + rel)
                # Fixed expected fingerprints from the original delivered package.
                expected = baseline("baseline_etapa2/CHECKSUMS.sha256").decode("utf-8").splitlines()
                matches = [line.split(maxsplit=1)[0] for line in expected if line.endswith("  " + rel)]
                self.assertEqual(len(matches), 1)
                self.assertEqual(hashlib.sha256(reference).hexdigest(), matches[0])

    def test_release_1_backup_is_unmodified(self):
        backup = baseline("baseline_release1/main_v09.3.py")
        self.assertEqual(hashlib.sha256(backup).hexdigest(),
                         "a50f0dc12196c56154351c584f6782749d35a2054ec7025b6ac74426c6a3f495")

    def test_current_dependencies_unchanged(self):
        for filename in ("requirements.txt", "requirements-optional.txt"):
            self.assertEqual((ROOT / filename).read_bytes(),
                             baseline(filename))

    def test_all_current_python_sources_have_valid_syntax(self):
        for path in CURRENT.rglob("*.py"):
            with self.subTest(file=str(path.relative_to(ROOT))):
                ast.parse(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
