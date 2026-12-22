"""Release 2 / Step 6 regressions: pure policies plus Qt-import smoke with stubs."""
import ast
import sys
import unittest
from pathlib import Path

from reader_comix.reading.languages import (
    adapted_ink, char_script, contextual_script, first_strong_direction,
    safe_language_tag, safe_text_direction, script_profile, script_spans,
)
from tests.isolation import run_python

ROOT = Path(__file__).resolve().parents[1]


class UnicodeTextTests(unittest.TestCase):
    def test_detects_requested_writing_systems(self):
        examples = {
            'Greek': 'Ελληνικά', 'Cyrillic': 'Привет мир',
            'Arabic': 'مرحبًا بالعالم', 'Han': '中文测试',
            'Hiragana': 'こんにちは', 'Katakana': 'カタカナ',
            'Hangul': '안녕하세요',
        }
        for expected, sample in examples.items():
            with self.subTest(script=expected):
                self.assertGreater(script_profile(sample).get(expected, 0), 0)

    def test_mixed_scripts_and_japanese_kanji_context(self):
        sample = 'Alpha Ελληνικά, Привет; مرحبا; 東京です; 한글.'
        detected = script_profile(sample)
        self.assertIn('Greek', detected)
        self.assertIn('Cyrillic', detected)
        self.assertIn('Arabic', detected)
        self.assertIn('Han', detected)
        self.assertIn('Hiragana', detected)
        self.assertIn('Hangul', detected)
        self.assertEqual(contextual_script('Han', detected), 'Japanese')
        self.assertEqual(contextual_script('Han', {'Han': 42}), 'Han')

    def test_utf16_cursor_offsets_and_surrogates(self):
        spans = script_spans('A🙂مرحبا🙂漢字', {'Han': 2})
        self.assertEqual(spans[0], (3, 5, 'Arabic'))
        self.assertEqual(spans[1], (10, 2, 'Han'))

    def test_combining_diacritics_keep_previous_script(self):
        spans = script_spans('ب\u0650ت')
        self.assertEqual(spans, [(0, 3, 'Arabic')])

    def test_direction_is_first_strong_character(self):
        self.assertEqual(first_strong_direction('… مرحبا Hello'), 'rtl')
        self.assertEqual(first_strong_direction('… Hello مرحبا'), 'ltr')
        self.assertIsNone(first_strong_direction('123 !'))

    def test_xhtml_direction_and_language_sanitization(self):
        self.assertEqual(safe_text_direction('RTL'), 'rtl')
        self.assertIsNone(safe_text_direction('rtl; color:red'))
        self.assertEqual(safe_language_tag('zh-Hans'), 'zh-Hans')
        self.assertEqual(safe_language_tag('ar'), 'ar')
        self.assertIsNone(safe_language_tag('ar" onclick="bad()'))
        self.assertIsNone(safe_language_tag('x' * 40))

    def test_dark_mode_only_swaps_black_white(self):
        args = ('#000000', '#ffffff', '#99ccff')
        self.assertEqual(adapted_ink('#000000', *args), '#ffffff')
        self.assertEqual(adapted_ink('#ffffff', *args), '#ffffff')
        for color in ('#bb0000', '#00cc44', '#0077ee', '#888888'):
            self.assertEqual(adapted_ink(color, *args), color)
        self.assertEqual(adapted_ink(None, *args), '#ffffff')
        self.assertEqual(adapted_ink(None, *args, is_link=True), '#99ccff')
        self.assertEqual(adapted_ink('#ffffff', '#ffffff', '#000000', '#85002a'), '#ffffff')


class MultilingualIntegrationContracts(unittest.TestCase):
    def test_removed_font_is_not_distributed_as_source_or_shown_in_selector(self):
        self.assertFalse((ROOT / 'reader_comix/reading/font_data.py').exists())
        src = (ROOT / 'reader_comix/reading/appearance.py').read_text('utf8')
        self.assertIn("READING_FONTS = ('Arial', 'Times New Roman')", src)
        app = (ROOT / 'reader_comix/legacy_app.py').read_text('utf8')
        self.assertNotIn('from .reading.font_data import', app)
        self.assertNotIn("'dark' if effective == 'black'", app)

    def test_previously_saved_font_is_migrated_to_default(self):
        stubscript = r'''
import sys, types
class FakeQt:
    class AlignmentFlag:
        AlignLeft = 1
        AlignHCenter = 2
        AlignRight = 4
        AlignJustify = 8
class FakeFontDb:
    class WritingSystem:
        Arabic = 1
        Japanese = 2
    @staticmethod
    def families(system=None):
        return ['Arial', 'Microsoft YaHei'] if system is None else ['Yu Gothic']
    @staticmethod
    def writingSystems(name):
        return [1] if name == 'Arial' else []
mods = {'PySide6.QtCore': {'Qt': FakeQt, 'QRectF': object},
        'PySide6.QtGui': {'QFontDatabase': FakeFontDb, 'QPalette': object},
        'PySide6.QtWidgets': {'QApplication': object}}
sys.modules['PySide6'] = types.ModuleType('PySide6')
for name, symbols in mods.items():
    obj=types.ModuleType(name)
    for k,v in symbols.items(): setattr(obj,k,v)
    sys.modules[name]=obj
from reader_comix.reading.appearance import validate_configuration, script_fallback_family, READING_FONTS
assert 'OpenDyslexic' not in READING_FONTS
assert script_fallback_family('Arabic', 'Arial') is None
assert script_fallback_family('Japanese', 'Arial') == 'Yu Gothic'
value=dict(version=1, typography=('OpenDyslexic', 12), theme='white', margin='medium',
 alignment='original', fit=True, width_fit=False, double_page=False, continuous=False,
 rtl=False, cover_alone=True, scale=1.0, filter_mode='original', filter_strength=100)
assert validate_configuration(value)['typography'] is None
assert value['typography'] == ('OpenDyslexic', 12)  # non-mutating validation
'''
        run = run_python([sys.executable, '-c', stubscript], cwd=ROOT,
                             text=True, capture_output=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stdout + '\n' + run.stderr)

    def test_epub_parser_preserves_safe_language_metadata(self):
        script = r'''
import sys,types
class StubMeta(type):
    def __getattr__(cls, name): return Stub()
class Stub(metaclass=StubMeta):
    def __init__(self, *a, **k):pass
class Sentinel:
    def __getattr__(self,n):return self
    def __call__(self,*a,**k):return self
    def __or__(self,v):return self
    def __ror__(self,v):return self
sys.modules['PySide6']=types.ModuleType('PySide6')
for name in ['QtCore','QtGui','QtWidgets']:
    module=types.ModuleType('PySide6.'+name)
    def missing(attr):
        if attr=='Qt':return Sentinel()
        return Stub
    module.__getattr__=missing
    sys.modules[module.__name__]=module
from reader_comix.formats.epub import EpubHtml, EpubPackage, epub_css
class Package:
    names=set()
    html_names=set()
    def image(self,*a):return Stub()
parser=EpubHtml(Package(),'EPUB/chapter.xhtml')
parser.feed('<html lang="ar" dir="rtl"><body><p dir="rtl" lang="ar">مرحبا</p>'
            '<p lang="zh-Hans" dir="ltr">中文</p>'
            '<p dir="oops" lang="bad bad">keep</p></body></html>')
parser.close()
html=''.join(parser.output)
assert parser.document_dir=='rtl'
assert parser.document_lang=='ar'
assert '<p dir="rtl" lang="ar">' in html
assert '<p dir="ltr" lang="zh-Hans">' in html
assert 'dir="oops"' not in html
assert 'lang="bad bad"' not in html
assert 'مرحبا' in ''.join(parser.plain)
css=epub_css('p { color:#c82333; background-color:#eeeeee; color:var(--danger); }')
assert 'color:#c82333' in css
assert 'background-color:#eeeeee' in css
assert 'var(' not in css
pkg=EpubPackage('samples/EPUB_multilingue_teste.epub')
assert len(pkg.spine) == 4
assert pkg.title == 'Teste multilíngue Reader.ComiX'
assert all(name in pkg.names for name in pkg.spine)
pkg.close()
'''
        run = run_python([sys.executable, '-c', script], cwd=ROOT,
                             text=True, capture_output=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stdout + '\n' + run.stderr)

    def test_unlabelled_rtl_blocks_get_direction_without_overwriting_authored_dir(self):
        source = (ROOT / 'reader_comix/formats/epub.py').read_text('utf8')
        self.assertIn("first_strong_direction(block.text()) == 'rtl'", source)
        self.assertIn('not fmt.hasProperty(QTextFormat.Property.LayoutDirection)', source)
        self.assertIn('fmt.setLayoutDirection(Qt.LayoutDirection.RightToLeft)', source)

    def test_native_pdf_and_fixed_epub_engines_unchanged(self):
        # This historical guard used to require pdf.py to be byte-identical
        # to Stage 5B. In PR2/Step2 we intentionally change OCR reflow only.
        # Compare the native/fixed readers at the AST level instead.
        from zipfile import ZipFile
        from io import BytesIO
        from tests.baseline_archive import prior_archive
        with ZipFile(BytesIO(prior_archive('5B'))) as archive:
            old = ast.parse(archive.read('Reader_ComiX_Release2_Etapa5B/reader_comix/formats/pdf.py'))
        new = ast.parse((ROOT/'reader_comix/formats/pdf.py').read_text('utf8'))
        # RC-015 removes only the raw exception suffix in the historical
        # fixed-layout EPUB failure. Keep every other AST comparison intact.
        fixed = next(n for n in old.body if isinstance(n, ast.ClassDef) and n.name == 'FixedEpubBook')
        prefix = 'Não foi possível abrir o EPUB. Confira se está completo e sem DRM.'
        legacy = ast.parse("ValueError(" + repr(prefix + '\n') + " + str(error))", mode='eval').body
        matches = [n for n in ast.walk(fixed) if isinstance(n, ast.Raise)
                   and n.exc and ast.dump(n.exc) == ast.dump(legacy)]
        self.assertEqual(len(matches), 1)
        matches[0].exc.args = [ast.Constant(value=prefix)]

        def klass(tree, name):
            cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)
            if name == 'PdfBook':
                # PERF-010 deferred OCR imports. PERF-015 releases the Windows handle.
                # Keep signatures and the complete AST of all rendering methods.
                for method in cls.body:
                    if isinstance(method, ast.FunctionDef) and method.name in ('__init__', 'close'):
                        method.body = []
            return ast.dump(cls, include_attributes=False)
        for name in ('PdfBook', 'FixedEpubBook', 'PdfReflowResources'):
            with self.subTest(engine=name):
                self.assertEqual(klass(old, name), klass(new, name))


if __name__ == '__main__':
    unittest.main()
