"""PR2 step 2: exercise actual PDF reflow object without real Qt, then Qt if available."""

import importlib.util
import os
import sys
import unittest
from pathlib import Path
from tests.isolation import run_python

ROOT=Path(__file__).resolve().parents[1]


class PdfReflowIntegrationTests(unittest.TestCase):
    def test_real_pdf_reflow_construction_with_qt_layout_stubs(self):
        process=run_python([sys.executable,'tools/validate_step2_reflow_fakeqt.py'],
            cwd=ROOT,text=True,capture_output=True,timeout=30)
        self.assertEqual(process.returncode,0,process.stdout+'\n'+process.stderr)
        self.assertIn('FakeQt PDF init successful',process.stdout)

    @unittest.skipUnless(importlib.util.find_spec('PySide6'),
                         'PySide6 indisponível; executar este teste no Windows de validação')
    def test_real_qt_font_margin_and_search_after_ocr(self):
        script=r'''
import json
from pathlib import Path
from PySide6.QtWidgets import QApplication
from reader_comix.formats.pdf import PdfReflowBook
application=QApplication.instance() or QApplication([])
records=json.loads(Path('samples/OCR_adaptavel_referencia_PR2.json').read_text('utf8'))
book=PdfReflowBook('samples/PDF_OCR_adaptavel_PR2.pdf',ocr_records={int(k):v for k,v in records.items()})
assert book.chapters[0]['from_ocr']
assert 'ADAPTAVEL' in book.text(0)
hits=book.matches(0,'texto desta pagina')
assert len(hits)>0
assert len(book.source_rectangles(book.range_anchor(0,hits[0][0],hits[0][1])))>0
old_count=len(book.pages)
book.reflow(('Arial',28),margin='wide',alignment='left')
assert len(book.pages)>=old_count
assert book.matches(0,'texto desta pagina')
book.reflow(('Arial',12),margin='thin',alignment='original')
assert book.matches(0,'texto desta pagina')
book.close()
print('QTextDocument OCR reflow/fonte/margens/busca OK')
'''
        env=os.environ.copy()
        if sys.platform.startswith('linux'):
            env.setdefault('QT_QPA_PLATFORM','offscreen')
        process=run_python([sys.executable,'-c',script], qt=True,cwd=ROOT,env=env,
            text=True,capture_output=True,timeout=90)
        self.assertEqual(process.returncode,0,process.stdout+'\n'+process.stderr)

if __name__=='__main__':
    unittest.main()
