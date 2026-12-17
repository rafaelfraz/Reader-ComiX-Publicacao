"""Full Reader window, isolated Qt settings and disposable database."""
import sys, os, time, statistics, json, tempfile, hashlib
from pathlib import Path
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QMessageBox
sys.path.insert(0, sys.argv[1])
from reader_comix.legacy_app import Reader

with tempfile.TemporaryDirectory() as tmp:
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat,QSettings.Scope.UserScope,tmp)
    app=QApplication([])
    def fail(*args):
        raise RuntimeError(str(args[1:]))
    QMessageBox.warning=QMessageBox.critical=fail
    w=Reader(Path(tmp)/'test.db')
    w.resize(1280,800)
    w.show()
    app.processEvents()
    assert w.open_book(str(Path(sys.argv[2]).resolve()))
    digest=hashlib.sha256()
    times=[]
    for double,rtl,indices in [(False,False,range(1,9)),(False,False,[20,3,1,0]),(True,False,[1,3,5]),(True,True,[3,1,0])]:
        w.double_page,w.rtl=double,rtl
        for i in indices:
            start=time.perf_counter()
            w.move(i-w.index)
            w.page.repaint()
            app.processEvents()
            if isinstance(indices,range):
                times.append((time.perf_counter()-start)*1000)
                time.sleep(.06)
            assert w.index==i and w.page.pixmap() and not w.original.isNull()
            assert [k for k,_ in w.page_regions]==w.spread()[::(-1 if rtl else 1)]
            image=w.page.pixmap().toImage()
            digest.update(bytes(image.constBits()))
    w.close()
    print(digest.hexdigest())
    print('BENCH_METRICS '+json.dumps(dict(turn_ms=statistics.median(times))))
