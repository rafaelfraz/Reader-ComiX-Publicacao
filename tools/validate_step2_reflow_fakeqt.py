"""Validates the real PdfReflowBook constructor using mocked Qt rendering only.

NOT a visual/rendering test: use TESTE_WINDOWS_PR2_2.md for Qt GUI.
"""
import json,sys,types,re,html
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
 for_op=0
for name in ('QtCore','QtGui','QtWidgets'):
 mod=types.ModuleType('PySide6.'+name)
 def get(n):
  if n=='Qt':return Placeholder()
  return Stub
 mod.__getattr__=get
 sys.modules[mod.__name__]=mod
sys.modules['PySide6']=types.ModuleType('PySide6')
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reader_comix.formats import epub,pdf
pdf.reading_colors=lambda x:('#fff','#000','#800')
class Doc:
 def __init__(self,markup):
  paragraphs=re.findall(r'<p>(.*?)</p>',markup,re.S)
  self.plain='\n'.join(html.unescape(re.sub('<[^>]+>','',p)) for p in paragraphs)
 def toPlainText(self):return self.plain
 def pageCount(self):return 1
 def find(self,*a):raise AssertionError('Native find called')
epub.EpubBook.chapter=lambda self,i:Doc(self.chapters[i]['html'])
records=json.loads(Path('samples/OCR_adaptavel_referencia_PR2.json').read_text('utf8'))
book=pdf.PdfReflowBook('samples/PDF_OCR_adaptavel_PR2.pdf',ocr_records={int(k):v for k,v in records.items()})
assert len(book.ocr_reflow_pages)==2
assert len(book.pages)==2
assert book.chapters[0]['from_ocr']
assert not book.chapters[0]['fallback']
assert len(book.chapters[0]['source_chars'])>100
assert len(book.chapters[1]['source_chars'])>100
assert 'ADAPTAVEL' in book.chapters[0]['html']
print('FakeQt PDF init successful, pages:',len(book.pages),'mapped glyphs:',[len(x['source_chars']) for x in book.chapters])
book.close()
