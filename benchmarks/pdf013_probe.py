"""Independent PDF-013 font repagination test; same real PDF and Qt for A/B."""
import os,sys,json,time,hashlib,statistics
from pathlib import Path
import tempfile
root=Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
os.environ['QT_QPA_PLATFORM']='offscreen'

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontDatabase
from reader_comix.formats.pdf import PdfReflowBook
from reader_comix.reading.appearance import reading_font_family
import pymupdf,PySide6
app=QApplication([])
if os.getenv('QT_QPA_FONTDIR'):
    for font in Path(os.environ['QT_QPA_FONTDIR']).glob('*.ttf'):
        QFontDatabase.addApplicationFont(str(font))
assert all(reading_font_family(n) for n in ['Arial','Times New Roman'])
temp = tempfile.TemporaryDirectory()
if len(sys.argv) > 2:
    fixture = Path(sys.argv[2])
else:
    fixture = Path(temp.name) / 'synthetic100.pdf'
    with pymupdf.open() as document:
        for n in range(1, 101):
            page = document.new_page(width=595, height=842)
            page.insert_text((48, 40), f'Benchmark synthetic page {n:04}', fontsize=14)
            for j in range(25):
                page.insert_text((48, 70 + j*24),
                    f'Page {n:04}, line {j:02}. Public-domain style generated test sentence.', fontsize=10)
        document.save(str(fixture), deflate=True)
book=PdfReflowBook(fixture,cache_dir=False)
assert book.source_count==100 and len(book.chapters)==100
locs=[book.location(book.offsets[i],fraction=.15) for i in [0,21,49,75,99]]
def snapshot():
    counts=[c['count'] for c in book.chapters]
    assert len(counts)==100 and all(c>0 for c in counts) and sum(counts)==book.total
    assert list(book.pages)==list(range(book.total))
    assert book.offsets==[sum(counts[:i]) for i in range(len(counts))]
    resolved=[book.resolve_location(l) for l in locs]
    for i,p in zip([0,21,49,75,99],resolved):
        assert book.offsets[i]<=p<book.offsets[i]+counts[i]
        assert book.chapter(i).pageCount()==counts[i]
    anchors=[book.range_anchor(i,2,15) for i in [0,21,49,75,99]]
    source=[book.source_rectangles(a) for a in anchors]
    return {'counts':counts,'offsets':book.offsets[:],'total':book.total,'resolved':resolved,'anchors':anchors,'source_rectangles':source}
steps=[('A','new',('Arial',18),'medium','original'),('B','new',('Times New Roman',28),'wide','left'),
       ('A','repeat',('Arial',18),'medium','original'),('C','new',('Arial',40),'thin','justify'),
       ('B','repeat',('Times New Roman',28),'wide','left')]
rows=[];states={}
for name,kind,typ,margin,alignment in steps:
    progress=[]
    t=time.perf_counter_ns(); cpu=time.process_time_ns()
    book.reflow(typ,lambda i,n:progress.append((i,n)),margin=margin,alignment=alignment)
    ms=(time.perf_counter_ns()-t)/1e6
    cpu_ms=(time.process_time_ns()-cpu)/1e6
    assert progress==[(i,100) for i in range(100)]
    state=snapshot()
    digest=hashlib.sha256(json.dumps(state,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    if name in states:assert states[name]==digest
    states[name]=digest
    rows.append({'name':name,'kind':kind,'ms':ms,'cpu_ms':cpu_ms,'total_pages':state['total'],'digest':digest,'state':state})
book.close()
print(json.dumps({'fixture_sha256':hashlib.sha256(fixture.read_bytes()).hexdigest(),
                  'file_sha256':{f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in ['reader_comix/formats/epub.py','reader_comix/formats/pdf.py']},
                  'font_families':{n:reading_font_family(n) for n in ['Arial','Times New Roman']},'qt':PySide6.__version__,'pymupdf':pymupdf.__version__,
                  'rows':rows}),flush=True)

