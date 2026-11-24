"""Run PdfReflowBook against the real PyMuPDF fixture with a minimal Qt layout stub.

Verifies extraction/merging and source mapping; NOT a Qt GUI or appearance test.
"""
import html, json, re, sys, types, hashlib
from pathlib import Path

class Placeholder:
    def __getattr__(self,n):return self
    def __call__(self,*a,**k):return self
    def __or__(self,x):return self
    def __ror__(self,x):return self
class Meta(type):
    def __getattr__(cls,n):return Placeholder()
class Stub(metaclass=Meta):
    def __init__(self,*a,**kw):pass
    def __getattr__(self,n):return Placeholder()
for name in ('QtCore','QtGui','QtWidgets'):
    module=types.ModuleType('PySide6.'+name)
    module.__getattr__=lambda name:Placeholder() if name=='Qt' else Stub
    sys.modules[module.__name__]=module
sys.modules['PySide6']=types.ModuleType('PySide6')
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from reader_comix.formats import epub,pdf
pdf.reading_colors=lambda x:('#fff','#000','#800')

class Cursor:
    def __init__(self,pos,size):self.pos,self.size=pos,size
    def isNull(self):return self.pos < 0
    def selectionStart(self):return self.pos
    def selectionEnd(self):return self.pos+self.size
class Doc:
    def __init__(self,markup):
        paragraphs=re.findall(r'<p>(.*?)</p>',markup,re.S)
        self.plain='\n'.join(html.unescape(re.sub('<[^>]+>','',p)) for p in paragraphs)
    def toPlainText(self):return self.plain
    def pageCount(self):return 1
    def find(self,text,position):return Cursor(self.plain.find(text,position),len(text))
epub.EpubBook.chapter=lambda self,index:Doc(self.chapters[index]['html'])
source=root/'samples/PDF_misto_PR2_passo3B.pdf'
original=hashlib.sha256(source.read_bytes()).hexdigest()
records=json.loads((root/'samples/OCR_misto_referencia_PR2_3B.json').read_text('utf8'))
book=pdf.PdfReflowBook(source,ocr_records={int(k):v for k,v in records.items()})
assert len(book.chapters)==7
assert book.ocr_reflow_pages==[1,2],book.ocr_reflow_pages
assert book.mixed_pages==[2],book.mixed_pages
assert book.visual_fallback_pages==[4,6]
assert book.vector_fallback_pages==[6]
assert book.table_pages==[3]
assert 'PAGINA 1' in book.chapters[0]['html']
assert len(book.chapters[0]['source_chars'])>20
assert 'reorganizar' in book.chapters[1]['html']
assert 'Texto reconhecido pelo OCR' in book.chapters[2]['html']
assert book.chapters[2]['html'].count('Texto reconhecido pelo OCR') == 1
assert len(book.chapters[2]['source_chars'])>20
assert 'Tabela preservada' in book.chapters[3]['html']
assert 'PRODUTO' not in book.chapters[3]['html']
assert book.chapters[4]['facsimile'] and book.chapters[4]['fallback']
assert 'original-4' in book.chapters[4]['html']
assert book.chapters[6]['facsimile'] and 'original-6' in book.chapters[6]['html']
assert '<table width="100%"' in book.chapters[5]['html']
assert '<td width="50%" valign="top">' in book.chapters[5]['html']
assert book.chapters[5]['html'].find('PAGINA 6') < book.chapters[5]['html'].find('<table')
assert book.chapters[5]['html'].find('A leitura segue aqui') < book.chapters[5]['html'].find('COLUNA DIREITA')
assert book.chapters[2]['html'].count('Texto reconhecido pelo OCR') == 1
assert 'PAGINA 2 - APENAS DIGITALIZADA' not in book.chapters[2]['html']
assert hashlib.sha256(source.read_bytes()).hexdigest()==original
print('FakeQt mixed PDF passed: seven page types, source mapping, tables and illustration safety')
book.close()
