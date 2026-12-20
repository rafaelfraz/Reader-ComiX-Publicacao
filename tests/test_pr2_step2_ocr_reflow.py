"""Pré-Release 2 / Passo 2: OCR -> PDF reflow without requiring Qt.

This covers the actual cache payload, OCR paragraph boundaries, UTF-16
source selection, persistence and an untouched original PDF. Qt rendering is
separately tested on a Windows machine with PySide6 installed.
"""

import ast
import hashlib
import html
import json
import re
import tempfile
import unittest
from pathlib import Path

from reader_comix.reading.ocr_reflow import (
    _word_box, ocr_paragraphs, source_character_positions,
)
from reader_comix.storage.library import Library
from tests.test_library import runtime

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT/'samples/PDF_OCR_adaptavel_PR2.pdf'
REFERENCE = ROOT/'samples/OCR_adaptavel_referencia_PR2.json'


def record(words):
    return {'version': 1, 'words': [
        {'text': word, 'line': list(line), 'bbox': list(box), 'confidence': 92.3}
        for word, line, box in words
    ], 'confidence': 92.3, 'rotation': 0}


class OcrReflowTests(unittest.TestCase):
    def test_paragraphs_and_tesseract_order(self):
        ocr = record([
            ('Capítulo', (1, 1, 1), (12, 10, 50, 12)),
            ('primeiro', (1, 1, 1), (68, 10, 49, 12)),
            ('segunda', (1, 1, 2), (12, 30, 52, 10)),
            ('linha', (1, 1, 2), (67, 30, 30, 10)),
            ('Outro', (2, 1, 1), (12, 80, 40, 10)),
            ('parágrafo', (2, 1, 1), (54, 80, 65, 10)),
        ])
        paragraphs = ocr_paragraphs(ocr, 200, 300)
        self.assertEqual([p.text for p in paragraphs],
                         ['Capítulo primeiro segunda linha', 'Outro parágrafo'])
        self.assertEqual(paragraphs[0].bbox, (12, 10, 117, 40))
        self.assertIsNone(paragraphs[0].characters[8][1])  # inserted space
        self.assertEqual(''.join(c for c,_ in paragraphs[0].characters), paragraphs[0].text)

    def test_html_escape_and_rtl_unmodified(self):
        ocr = record([('<texto>', (1,1,1), (3,4,40,8)),
                      ('مرحبا', (1,1,1), (46,4,45,9)),
                      ('&', (1,1,1), (95,4,8,8))])
        paragraphs = ocr_paragraphs(ocr, 180, 200)
        self.assertEqual(paragraphs[0].text, '<texto> مرحبا &')
        self.assertEqual(html.escape(paragraphs[0].text), '&lt;texto&gt; مرحبا &amp;')
        self.assertEqual(len(paragraphs[0].characters), len(paragraphs[0].text))

    def test_malformed_word_boxes_are_rejected_safely(self):
        self.assertIsNone(_word_box([10, 10, -3, 5], 100, 100))
        self.assertIsNone(_word_box([float('nan'), 0, 3, 4], 100, 100))
        self.assertIsNone(_word_box([1000, 0, 3, 4], 100, 100))
        self.assertEqual(_word_box([-5, -3, 15, 10], 100, 100), (0,0,10,7))
        ocr=record([('texto', (1,1,1), (3,3,15,10)),
                    ('invisível', (1,1,1), (500,500,10,10))])
        self.assertEqual(ocr_paragraphs(ocr, 200, 200)[0].text,'texto')
        self.assertEqual(ocr_paragraphs({'version': 9, 'words':ocr['words']},200,200),[])

    def test_unicode_offsets_for_qt_selection(self):
        a=('A🙂',(('A',(1,2,10,8)),('🙂',(12,2,10,8))))
        b=('B',(('B',(1,20,12,8)),))
        result=source_character_positions('A🙂\nB',[a,b])
        self.assertEqual([(x,y) for x,y,_ in result],[(0,1),(1,3),(4,5)])
        self.assertEqual(result[1][2],(12,2,10,8))

    def test_duplicate_words_use_correct_sequential_positions(self):
        mapping=source_character_positions('texto\ntexto',[
            ('texto',tuple((c,(3,4,20,8)) for c in 'texto')),
            ('texto',tuple((c,(3,24,20,8)) for c in 'texto'))])
        self.assertEqual((mapping[0][0],mapping[5][0]),(0,6))
        with self.assertRaisesRegex(ValueError,'associar'):
            source_character_positions('texto errado', [('inexistente',tuple((c,(0,0,1,1)) for c in 'inexistente'))])

    def test_tesseract_real_scanned_fixture_reflows_without_source_modification(self):
        import pymupdf
        self.assertTrue(SAMPLE.is_file())
        before=hashlib.sha256(SAMPLE.read_bytes()).hexdigest()
        records=json.loads(REFERENCE.read_text('utf8'))
        with pymupdf.open(SAMPLE) as document:
            self.assertEqual(document.page_count,2)
            for i,page in enumerate(document):
                self.assertEqual(page.get_text().strip(), '', 'Fixture must be image-only')
                paragraphs=ocr_paragraphs(records[str(i)],page.rect.width,page.rect.height)
                self.assertGreaterEqual(len(paragraphs),3)
                text='\n'.join(p.text for p in paragraphs)
                self.assertIn('adaptavel',text.lower())
                self.assertTrue(all(0 <= p.bbox[0] < page.rect.width for p in paragraphs))
                self.assertEqual(sum(len(p.text) for p in paragraphs),
                                 sum(len(p.characters) for p in paragraphs))
                # Simulate the exact plaintext structure generated for Qt:
                plain='\n'.join(p.text for p in paragraphs)
                mapping=source_character_positions(plain,[(p.text,p.characters) for p in paragraphs])
                self.assertGreater(len(mapping),100)
                self.assertTrue(all(start < end for start,end,box in mapping))
        self.assertEqual(hashlib.sha256(SAMPLE.read_bytes()).hexdigest(),before)

    def test_sqlite_ocr_records_persist_and_source_fingerprint_rejects_changes(self):
        source=SAMPLE.read_bytes()
        payload=json.loads(REFERENCE.read_text('utf8'))['0']
        with tempfile.TemporaryDirectory() as folder:
            book=Path(folder)/'digitalizado.pdf'
            book.write_bytes(source)
            library=Library(Path(folder)/'library.sqlite3',runtime=runtime())
            library.add(book,2)
            fingerprint=hashlib.sha256(source).hexdigest()
            library.save_ocr_page(book,fingerprint,0,payload)
            self.assertEqual(library.ocr_records(book)[0]['words'][0]['text'],'TESTE')
            library.db.close()
            again=Library(Path(folder)/'library.sqlite3',runtime=runtime())
            self.assertIn(0,again.ocr_records(book))
            book.write_bytes(source + b'\n% new revision')
            self.assertEqual(again.ocr_records(book),{})
            again.db.close()

    def test_controller_uses_reflow_and_offers_activation_after_ocr(self):
        pdf=(ROOT/'reader_comix/formats/pdf.py').read_text('utf8')
        ui=(ROOT/'reader_comix/legacy_app.py').read_text('utf8')
        self.assertIn('ocr_paragraphs(remaining, page.rect.width, page.rect.height)',pdf)
        self.assertIn("'from_ocr':from_ocr",pdf)
        self.assertIn('source_character_positions(',pdf)
        self.assertIn("candidate = PdfReflowBook(path, None if incremental else preparing,",ui)
        self.assertIn("records, progressive=incremental)",ui)
        self.assertIn('self.library.ocr_records(path)',ui)
        self.assertIn('self.toggle_pdf_adaptive(True)',ui)
        self.assertIn('PDF adaptável após OCR:',ui)
        ast.parse(pdf);ast.parse(ui)

if __name__=='__main__':
    unittest.main()
