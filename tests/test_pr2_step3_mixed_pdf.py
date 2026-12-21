"""PR2 Passo 3: mixed raster/native/OCR content is never silently discarded."""
import hashlib
import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path

import pymupdf
from PIL import Image
from io import BytesIO

from reader_comix.reading.mixed_pdf import (overlap_fraction,native_text_rectangles,
    unrepresented_ocr,table_boxes,illustrated_scan,text_only_raster,full_page_raster,merge_segments,complex_vector_art)
from reader_comix.reading.ocr_reflow import ocr_paragraphs
from tests.isolation import run_python

ROOT=Path(__file__).resolve().parents[1]
PDF=ROOT/'samples/PDF_misto_PR2_passo3B.pdf'
OCR=ROOT/'samples/OCR_misto_referencia_PR2_3B.json'


class MixedPdfLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records=json.loads(OCR.read_text('utf8'))

    def test_mix_pdf_fixture_has_six_distinct_layouts(self):
        with pymupdf.open(PDF) as source:
            self.assertEqual(source.page_count,7)
            self.assertIn('PAGINA 1',source[0].get_text())
            self.assertEqual(source[1].get_text().strip(),'')
            self.assertIn('CONTEUDO HIBRIDO',source[2].get_text())
            self.assertEqual(source[4].get_text().strip(),'')

    def test_native_and_ocr_are_complementary_not_duplicated(self):
        with pymupdf.open(PDF) as source:
            page=source[2]
            blocks=page.get_text('rawdict',sort=True)['blocks']
            rects=native_text_rectangles(blocks,page.rotation_matrix)
            raw=self.records['2']['words']
            remaining=unrepresented_ocr(self.records['2'],rects)
            self.assertEqual(len(remaining['words']),len(raw)-1)
            self.assertEqual(len(self.records['2']['words']),len(raw),'Cached OCR was mutated')
            paras=ocr_paragraphs(remaining,page.rect.width,page.rect.height)
            self.assertEqual(len(paras),1)
            self.assertIn('Texto reconhecido',paras[0].text)
            segments=merge_segments(blocks,paras,[],width=page.rect.width,height=page.rect.height)
            kinds=[s.kind for s in segments]
            self.assertIn('native',kinds)
            self.assertIn('ocr',kinds)
            self.assertEqual(kinds.count('image'),1,'Text-only scan should yield to OCR; photograph stays')

    def test_scanned_text_only_reflows_without_full_page_raster(self):
        with pymupdf.open(PDF) as source:
            page=source[1]
            blocks=page.get_text('rawdict',sort=True)['blocks']
            big=full_page_raster(blocks,page.rect.width,page.rect.height)
            self.assertIsNotNone(big)
            self.assertFalse(illustrated_scan(big['image']))
            paras=ocr_paragraphs(self.records['1'],page.rect.width,page.rect.height)
            segments=merge_segments(blocks,paras,[],skip_full_page=True,width=page.rect.width,height=page.rect.height)
            self.assertEqual(set(s.kind for s in segments),{'ocr'})

    def test_illustrated_full_page_scan_is_preserved(self):
        with pymupdf.open(PDF) as source:
            page=source[4]
            blocks=page.get_text('rawdict',sort=True)['blocks']
            big=full_page_raster(blocks,page.rect.width,page.rect.height)
            self.assertIsNotNone(big)
            self.assertTrue(illustrated_scan(big['image']))

    def test_ruled_table_detected_and_preserved_as_region(self):
        with pymupdf.open(PDF) as source:
            page=source[3]
            tables=table_boxes(page)
            self.assertEqual(len(tables),1)
            self.assertGreater(tables[0][2]-tables[0][0],400)
            blocks=page.get_text('rawdict',sort=True)['blocks']
            segments=merge_segments(blocks,[],tables,width=page.rect.width,height=page.rect.height)
            self.assertEqual(sum(s.kind=='table' for s in segments),1)
            self.assertTrue(any(s.kind=='native' and s.bbox[1]>330 for s in segments))
            self.assertFalse(any(s.kind=='native' and 160<s.bbox[1]<290 for s in segments))

    def test_two_column_reading_order_is_left_then_right(self):
        with pymupdf.open(PDF) as source:
            page=source[5]
            segments=merge_segments(page.get_text('rawdict',sort=True)['blocks'],[],width=page.rect.width,height=page.rect.height)
            left=[i for i,s in enumerate(segments) if s.kind=='native' and s.bbox[0]<250 and 110<s.bbox[1]<200]
            right=[i for i,s in enumerate(segments) if s.kind=='native' and s.bbox[0]>300 and 110<s.bbox[1]<200]
            self.assertTrue(left and right)
            self.assertLess(max(left),min(right))

    def test_vector_chart_is_never_silently_dropped(self):
        with pymupdf.open(PDF) as source:
            page=source[6]
            self.assertFalse(table_boxes(page))
            self.assertTrue(complex_vector_art(page,[]))
            self.assertIn('GRAFICO VETORIAL',page.get_text())

    def test_malformed_ocr_not_able_to_erase_native_text(self):
        record={'version':1,'words':[{'text':'!', 'bbox':[float('nan'),1,2,3],'line':[1,1,1]}]}
        self.assertEqual(unrepresented_ocr(record,[])['words'],[])
        self.assertEqual(overlap_fraction((0,0,10,10),(5,5,10,10)),.25)
        self.assertEqual(overlap_fraction((0,0,0,10),(5,5,10,10)),0)

    def test_non_visual_pdf_bytes_remain_unchanged(self):
        before=hashlib.sha256(PDF.read_bytes()).hexdigest()
        process=run_python([sys.executable,'tools/validate_step3_mixed_fakeqt.py'],
            cwd=ROOT,text=True,capture_output=True,timeout=35)
        self.assertEqual(process.returncode,0,process.stdout+'\n'+process.stderr)
        self.assertIn('FakeQt mixed PDF passed',process.stdout)
        self.assertEqual(hashlib.sha256(PDF.read_bytes()).hexdigest(),before)

    @unittest.skipUnless(importlib.util.find_spec('PySide6'),
                         'PySide6 indisponível; executar teste gráfico no Windows')
    def test_real_qt_mixed_reflow_and_source_selection(self):
        script=r'''
import json
from pathlib import Path
from PySide6.QtWidgets import QApplication
from reader_comix.formats.pdf import PdfReflowBook
app=QApplication.instance() or QApplication([])
records=json.loads(Path('samples/OCR_misto_referencia_PR2_3B.json').read_text('utf8'))
book=PdfReflowBook('samples/PDF_misto_PR2_passo3B.pdf',
    ocr_records={int(k):v for k,v in records.items()})
assert book.source_count == 7
assert book.mixed_pages == [2]
assert book.table_pages == [3]
assert book.visual_fallback_pages == [4,6]
assert book.matches(2,'Texto reconhecido pelo OCR')
assert '<table width="100%"' in book.chapters[5]['html']
assert book.chapters[5]['html'].find('PAGINA 6') < book.chapters[5]['html'].find('<table')
left=book.chapter(5).find('COLUNA ESQUERDA')
right=book.chapter(5).find('COLUNA DIREITA')
assert not left.isNull() and not right.isNull()
left_table=left.currentTable()
right_table=right.currentTable()
assert left_table is not None and right_table is not None
assert left_table == right_table and left_table.columns() == 2
layout=book.chapter(5).documentLayout()
left_box=layout.blockBoundingRect(left.block())
right_box=layout.blockBoundingRect(right.block())
assert right_box.x() > left_box.x(), (left_box,right_box)

for chapter, phrase in ((0,'PAGINA 1'),(1,'permite reorganizar'),
                        (2,'Texto reconhecido'),(3,'Texto normal')):
    hits=book.matches(chapter,phrase)
    assert hits,(chapter,phrase)
    boxes=book.source_rectangles(book.range_anchor(chapter,hits[0][0],hits[0][1]))
    assert boxes,(chapter,phrase)
img=[name for name in book.package.images if name.startswith('image-3-')]
assert img and not book.package.image(img[0]).isNull(),img
book.reflow(('Arial',28),margin='wide',alignment='left')
assert book.matches(2,'Texto reconhecido pelo OCR')
book.close()
print('Qt reflow mixed PDF OK')
'''
        env=os.environ.copy()
        if sys.platform.startswith('linux'):
            env.setdefault('QT_QPA_PLATFORM','offscreen')
        process=run_python([sys.executable,'-c',script], qt=True,cwd=ROOT,env=env,
            text=True,capture_output=True,timeout=90)
        self.assertEqual(process.returncode,0,process.stdout+'\n'+process.stderr)

    def test_ui_explicitly_notifies_of_tables_or_facsimiles(self):
        content=(ROOT/'reader_comix/legacy_app.py').read_text('utf8')
        self.assertIn("chapter.get('facsimile')",content)
        self.assertIn("chapter.get('tables')",content)
        self.assertIn("chapter.get('mixed')",content)
        self.assertIn('PDF original',content)


if __name__=='__main__':unittest.main()
