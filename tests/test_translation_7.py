"""Stage 7: pure-Python tests; GUI requires Windows/PySide6 validation."""
import ast
import json
import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from reader_comix.translation.engine import (OllamaTranslator, TranslationError,
    safe_translation_text, normalize_language, MAX_SOURCE_CHARS)
from reader_comix.translation.store import TranslationStore
from tests.isolation import run_python

ROOT=Path(__file__).resolve().parents[1]


class FakeResponse:
    def __init__(self,payload): self.payload=json.dumps(payload).encode('utf8')
    def __enter__(self):return self
    def __exit__(self,*args):return None
    def read(self,n):return self.payload[:n]


class TestOllama(unittest.TestCase):
    def test_input_restrictions(self):
        for value in ('', '  ', 'x'*(MAX_SOURCE_CHARS+1)):
            with self.subTest(value=value[:10]),self.assertRaises(ValueError):safe_translation_text(value)
        self.assertEqual(safe_translation_text(' hi \x00 '),'hi')
        with self.assertRaises(ValueError):normalize_language('invalid')

    def test_only_local_endpoint_and_nonstream(self):
        captures=[]
        def opener(req,timeout):
            captures.append((req.full_url,req.get_method(),json.loads(req.data)))
            return FakeResponse({'response':'Bom dia'})
        client=OllamaTranslator(opener=opener)
        result=client.translate('Good morning',source_lang='en',model='qwen2.5:3b')
        self.assertEqual(result,'Bom dia')
        url,method,body=captures[0]
        self.assertEqual(url,'http://127.0.0.1:11434/api/generate')
        self.assertEqual(method,'POST')
        self.assertIs(body['stream'],False)
        self.assertIn('<TEXTO>',body['prompt'])
        self.assertNotIn('api.openai.com',url)

    def test_list_models(self):
        client=OllamaTranslator(opener=lambda req,timeout:FakeResponse(
            {'models':[{'name':'qwen2.5:3b'},{'name':'gemma3:1b'},{}]}))
        self.assertEqual(client.installed_models(),['qwen2.5:3b','gemma3:1b'])

    def test_error_message_without_server(self):
        import urllib.error
        def offline(*args,**kwargs):raise urllib.error.URLError('Connection refused')
        with self.assertRaises(TranslationError) as error:
            OllamaTranslator(opener=offline).translate('hello',model='example:3b')
        self.assertIn('Ollama',str(error.exception))

    def test_reject_model_injection(self):
        with self.assertRaises(ValueError):
            OllamaTranslator().translate('hello',model='x\nhello')


class TestPersistence(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row
        self.storage=TranslationStore(self.db)

    def tearDown(self):self.db.close()

    def test_pdf_text_add_edit_remove(self):
        key='book-uuid-123'
        i=self.storage.insert(key,0,'pdf_page','Hello','Olá',model='local')
        self.assertEqual(self.storage.get(i,key)['translated'],'Olá')
        self.assertTrue(self.storage.update(i,key,source='Hello',translated='Bom dia'))
        self.assertEqual(self.storage.get(i,key)['translated'],'Bom dia')
        self.assertFalse(self.storage.remove(i,'other-book'))
        self.assertTrue(self.storage.remove(i,key))
        self.assertEqual(self.storage.list(key),[])

    def test_move_independent_of_path(self):
        book='persistent-id-across-rename'
        self.storage.insert(book,1,'pdf_page','Hello')
        self.assertEqual(len(self.storage.list(book,1)),1)
        self.assertEqual(self.storage.list(book)[0]['source'],'Hello')
        self.assertEqual(self.storage.list('another-id'),[])

    def test_invalid_boxes_and_kind(self):
        with self.assertRaises(ValueError):self.storage.insert('id',0,'x','Hi')
        with self.assertRaises(ValueError):self.storage.insert('id',0,'comic_region','Hi')
        with self.assertRaises(ValueError):self.storage.insert('id',0,'pdf_page','Hi',box=[.5,.3,.2,.6])

    def test_entries_limit(self):
        with patch('reader_comix.translation.store.MAX_ENTRIES_PER_BOOK',2):
            self.storage.insert('a',0,'pdf_page','x')
            self.storage.insert('a',1,'pdf_page','y')
            with self.assertRaises(ValueError):self.storage.insert('a',2,'pdf_page','z')


class TestPdfOnlyPolicy(unittest.TestCase):
    def test_comic_features_not_shipped(self):
        self.assertFalse((ROOT/'reader_comix/translation/balloons.py').exists())
        self.assertFalse((ROOT/'reader_comix/translation/overlay.py').exists())
        self.assertFalse((ROOT/'requirements-ai-optional.txt').exists())
        self.assertFalse((ROOT/'samples/CBZ_baloes_teste.cbz').exists())

    def test_pdf_only_panel(self):
        panel=(ROOT/'reader_comix/ui/translation_panel.py').read_text(encoding='utf8')
        for removed in ('detect_balloons', 'translate_pending', 'export_html', 'comic_region',
                        'detect_comic_text_regions', 'build_html_overlay', 'ComicArchive'):
            self.assertNotIn(removed, panel)
        self.assertIn('translate_pdf_page', panel)
        self.assertIn('translate_selection', panel)
        self.assertIn('isinstance(book, PdfBook)',panel)

    def test_legacy_comic_rows_are_preserved_not_dropped(self):
        db=sqlite3.connect(':memory:');db.row_factory=sqlite3.Row
        try:
            store=TranslationStore(db)
            db.execute('INSERT INTO translations(book_id, page, kind, source, box_json) VALUES(?,?,?,?,?)',
                       ('legacy',0,'comic_region','Old balloon',json.dumps([.1,.2,.4,.5])))
            db.commit()
            i=db.execute('SELECT id FROM translations WHERE book_id=?',('legacy',)).fetchone()[0]
            self.assertEqual(store.get(i,'legacy')['source'],'Old balloon')
            self.assertEqual(store.get(i,'legacy')['kind'],'comic_region')
        finally:
            db.close()

    def test_ollama_is_optional(self):
        requirements=(ROOT/'requirements.txt').read_text().lower()
        for token in ('ollama', 'opencv', 'torch', 'onnxruntime'):
            self.assertNotIn(token, requirements)


class TestIntegrationContracts(unittest.TestCase):
    def test_gui_structure_without_gui(self):
        code=(ROOT/'reader_comix/legacy_app.py').read_text(encoding='utf8')
        panel=(ROOT/'reader_comix/ui/translation_panel.py').read_text(encoding='utf8')
        for text in (code,panel):ast.parse(text)
        self.assertIn('self.make_translation_menu()',code)
        self.assertIn('self.translation_dock.bind_document()',code)
        self.assertIn('self.translation_dock.sync_page()',code)
        self.assertIn("'Tradução IA'",code)
        self.assertIn("self.reader.book.text(page)",panel)
        self.assertNotIn("Detectar textos de balões",panel)
        self.assertNotIn('os.system(',panel)

    def test_gui_modules_import_with_qt_stubs(self):
        import sys
        program = r'''
import sys, types
class Meta(type):
    def __getattr__(cls,name):return Stub()
class Stub(metaclass=Meta):
    def __init__(self,*a,**k):pass
    def __getattr__(self,name):return self
    def __call__(self,*a,**k):return self
    def __or__(self,other):return self
    def __ror__(self,other):return self
for name in ('QtCore','QtGui','QtWidgets'):
    mod=types.ModuleType('PySide6.'+name)
    def get(s):
        if s=='Signal':return lambda *a,**k: Stub()
        return Stub
    mod.__getattr__=get
    sys.modules[mod.__name__]=mod
sys.modules['PySide6']=types.ModuleType('PySide6')
from reader_comix.ui.translation_panel import TranslationDock, TranslationTask
from reader_comix.translation import TranslationStore, OllamaTranslator
assert TranslationDock and TranslationTask and TranslationStore and OllamaTranslator
'''
        completed=run_python([sys.executable,'-c',program],cwd=ROOT,
                                 capture_output=True,text=True,timeout=15)
        self.assertEqual(completed.returncode,0,completed.stderr)

    def test_sample_pdf_has_selectable_text(self):
        try:import pymupdf
        except ImportError:self.skipTest('Optional PyMuPDF not installed')
        with pymupdf.open(ROOT/'samples/PDF_traducao_teste.pdf') as pdf:
            self.assertEqual(len(pdf),2)
            self.assertIn('Hello reader',pdf[0].get_text())


if __name__=='__main__':unittest.main()
