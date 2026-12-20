"""Windows offscreen deterministic jump workload, synthetic raster provider."""
import os, sys, json, time, statistics, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtGui import QPixmap, QColor
from reader_comix.ui.widgets import ContinuousView

app=QApplication([])
def wait(ms):
    loop=QEventLoop()
    QTimer.singleShot(ms,loop.quit)
    loop.exec()

view=ContinuousView()
view.resize(880,720)
view.show()
view.transform=lambda pix, index: pix
wait(100)
events=[]
state={'stage':'attach','jump':-1, 'start_ns':0}
class SyntheticRaster:
    pages=range(300)
    def __init__(self):
        self.raster=QPixmap(800,1200)
        self.raster.fill(QColor('#4074AE'))
    def pixmap(self, index):
        events.append({'page':index,'visible':index in view.visible_indices(),'stage':state['stage'],'jump':state['jump'],
                       'ms':(time.perf_counter_ns()-state['start_ns'])/1e6})
        return self.raster
book=SyntheticRaster()
state['start_ns']=time.perf_counter_ns()
view.attach(book,0,0,'width',1)
wait(300)
assert set(view.visible_indices()) <= set(view.cache), (view.visible_indices(),view.cache.keys())
events.clear()
rows=[]
rapid=[15,36,57,78,99,120,141,162,183,204,225,246,267,288,9,34,161,280]
state['stage']='rapid'
for j, page in enumerate(rapid):
    state.update(jump=j,start_ns=time.perf_counter_ns())
    view.jump(page,0.0)
    expected=view.visible_indices()
    wait(12)
    rows.append({'jump':j,'page':page,'anchor':list(view.anchor()),'visible':expected,'loaded':sorted(set(view.cache)&set(expected))})
state.update(stage='settle',start_ns=time.perf_counter_ns())
wait(350)
final=view.visible_indices()
near=sorted(set(final+[max(0,final[0]-1),min(len(book.pages)-1,final[-1]+1)]))
# All pages on screen and the configured neighborhood must be loaded after settling.
assert set(final)<=set(view.cache), (final,view.cache.keys())
assert set(near)<=set(view.cache), (near,view.cache.keys())
assert all(row['anchor'][0]==row['page'] for row in rows)
assert all(row['visible']==row['loaded'] for row in rows), rows
assert not view.errors, view.errors
rss_cache=sum(p.width()*p.height()*4 for p in view.cache.values())
assert rss_cache <= view.cache_limit_bytes
rapid_events=[e for e in events if e['stage']=='rapid']
settle_events=[e for e in events if e['stage']=='settle']
report={'rapid_draws':len(rapid_events),'rapid_visible':sum(e['visible'] for e in rapid_events),'rapid_speculative':sum(not e['visible'] for e in rapid_events),
        'settle_draws':len(settle_events),'settle_speculative':sum(not e['visible'] for e in settle_events),'final_visible':final,
        'final_cache':sorted(view.cache),'cache_estimate_bytes':rss_cache,'rows':rows,'events':events,'viewport':[view.viewport().width(),view.viewport().height()],
        'widget_sha256':hashlib.sha256((Path(sys.argv[1])/'reader_comix/ui/widgets.py').read_bytes()).hexdigest()}
view.detach()
assert not view.cache and view.book is None and not view.loader.isActive()
wait(100)
assert len(events)==report['rapid_draws']+report['settle_draws']
view.close()
print(json.dumps(report),flush=True)
