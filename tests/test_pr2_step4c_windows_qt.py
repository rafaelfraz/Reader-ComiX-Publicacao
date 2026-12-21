"""Real Qt/PDFium integration (runs on user's Windows; offscreen on Linux)."""
import importlib.util
import os
from pathlib import Path
import sys
import unittest
from tests.isolation import run_python

ROOT=Path(__file__).resolve().parents[1]


class ActualQtRemoteTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('PySide6'),
        'PySide6 não instalado neste ambiente; executar no Windows do testador')
    def test_qpdfdocument_loads_qiodevice_and_renders_two_pages(self):
        script = r'''
from PySide6.QtWidgets import QApplication
from pathlib import Path
from reader_comix.cloud.ranges import RangeReader
from reader_comix.cloud.remote_books import RemotePdfBook
app=QApplication.instance() or QApplication([])
data=Path('samples/PDF_drive_remoto_PR2_4.pdf').read_bytes()
requests=[]
def fetch(a,b):
    requests.append((a,b))
    return data[a:b+1]
book=RemotePdfBook(RangeReader(len(data),fetch))
assert len(book.pages)==6, len(book.pages)
for page in (0,3):
    pix=book.pixmap(page)
    assert pix.width()>100 and pix.height()>100
book.close()
assert requests
print('QPdfDocument/QIODevice real OK - 6 paginas, 2 renderizadas')
'''
        env=os.environ.copy()
        if sys.platform.startswith('linux'):
            env['QT_QPA_PLATFORM']='offscreen'
        outcome=run_python([sys.executable,'-c',script], qt=True,cwd=ROOT,env=env,
            text=True,capture_output=True,timeout=55)
        self.assertEqual(outcome.returncode,0,outcome.stdout+'\n'+outcome.stderr)

    @unittest.skipUnless(importlib.util.find_spec('PySide6'),
        'PySide6 não instalado neste ambiente; executar no Windows do testador')
    def test_real_qt_cbz_async_page_loading(self):
        script=r'''
import time
from pathlib import Path
from PySide6.QtWidgets import QApplication
from reader_comix.cloud.ranges import RangeReader
from reader_comix.cloud.remote_books import RemoteComicArchive,RemotePagePending
app=QApplication.instance() or QApplication([])
data=Path('samples/CBZ_drive_remoto_PR2_4.cbz').read_bytes()
book=RemoteComicArchive(RangeReader(len(data),lambda a,b:data[a:b+1]))
try:
    for page in range(min(3,len(book.pages))):
        end=time.monotonic()+15
        while True:
            try:
                pix=book.pixmap(page)
                assert pix.width()>100 and pix.height()>100
                break
            except RemotePagePending:
                if time.monotonic()>end:raise TimeoutError('Pagina nao carregou')
                time.sleep(.025)
finally:
    book.close()
print('CBZ remote Qt real OK')
'''
        env=os.environ.copy()
        if sys.platform.startswith('linux'):
            env['QT_QPA_PLATFORM']='offscreen'
        outcome=run_python([sys.executable,'-c',script], qt=True,cwd=ROOT,env=env,
            text=True,capture_output=True,timeout=55)
        self.assertEqual(outcome.returncode,0,outcome.stdout+'\n'+outcome.stderr)
