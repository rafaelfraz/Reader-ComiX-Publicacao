"""OCR process management and adapters for PDF text selection."""

import csv
import io
import os
import re
import shutil
import subprocess
from pathlib import Path

from PySide6.QtCore import QEventLoop, QProcess, QSettings, QTimer, QRectF
from .epub import EpubSelection, ReadingCancelled
from .bundled_tools import app_tools_candidates
from ..reading.appearance import merge_text_rectangles



def find_tesseract():
    configured=QSettings('CMX','CMX').value('tesseract_path','',str)
    candidates=[configured, *(str(p) for p in app_tools_candidates('tesseract')), shutil.which('tesseract')]
    for base in (os.environ.get('ProgramFiles'),os.environ.get('ProgramFiles(x86)'),os.environ.get('LOCALAPPDATA')):
        if base:
            candidates.extend([str(Path(base)/'Tesseract-OCR'/'tesseract.exe'),
                               str(Path(base)/'Programs'/'Tesseract-OCR'/'tesseract.exe')])
    return next((str(Path(p)) for p in candidates if p and Path(p).is_file()),'')


def tesseract_languages(executable):
    if not executable: return []
    try:
        result=subprocess.run([executable,'--list-langs'],capture_output=True,timeout=8,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode:raise ValueError(result.stderr.decode('utf-8',errors='replace')[:700])
        return [s.strip() for s in result.stdout.decode('utf-8',errors='replace').splitlines()
                if re.fullmatch(r'[A-Za-z0-9_/]+',s.strip()) and s.strip() not in ('osd','equ')]
    except (OSError,subprocess.TimeoutExpired) as error:
        raise ValueError('Não foi possível iniciar o Tesseract. Confira o executável selecionado.') from error


def ocr_page_numbers(value,total):
    result=set()
    for part in value.split(','):
        match=re.fullmatch(r'\s*(\d+)\s*(?:-\s*(\d+)\s*)?',part)
        if not match:raise ValueError('Informe páginas como 1-3, 5, 8. Use a numeração original do PDF.')
        first=int(match[1]);last=int(match[2] or first)
        if not 1<=first<=last<=total:raise ValueError(f'As páginas devem estar entre 1 e {total}.')
        result.update(range(first-1,last))
    return sorted(result)


def parse_ocr_tsv(tsv,width,height,pixel_width,pixel_height,rotation,options):
    """Map OCR boxes back from the corrected raster to displayed PDF coordinates."""
    def source_box(x,y,w,h):
        corners=[]
        for a,b in ((x,y),(x+w,y),(x,y+h),(x+w,y+h)):
            if rotation==90:a,b=b,pixel_height-a
            elif rotation==180:a,b=pixel_width-a,pixel_height-b
            elif rotation==270:a,b=pixel_width-b,a
            corners.append((a*width/pixel_width,b*height/pixel_height))
        x0=max(0,min(a for a,b in corners));y0=max(0,min(b for a,b in corners))
        x1=min(width,max(a for a,b in corners));y1=min(height,max(b for a,b in corners))
        return [x0,y0,max(0,x1-x0),max(0,y1-y0)]
    words=[]
    for row in csv.DictReader(io.StringIO(tsv),delimiter='\t',quoting=csv.QUOTE_NONE):
        text=(row.get('text') or '').strip()
        if row.get('level')!='5' or not text:continue
        try:
            box=source_box(*(float(row[k]) for k in ('left','top','width','height')))
            confidence=max(0,min(100,float(row['conf'])))
            line=[int(row[k]) for k in ('block_num','par_num','line_num')]
        except (KeyError,ValueError,TypeError):continue
        if box[2]<=0 or box[3]<=0:continue
        words.append({'text':text,'bbox':box,'line':line,'confidence':confidence})
        if len(words)>20000:raise ValueError('O reconhecimento desta página excedeu o limite de palavras.')
    average=sum(w['confidence']*len(w['text']) for w in words)/max(1,sum(len(w['text']) for w in words))
    return dict(version=1,words=words,confidence=round(average,1),rotation=rotation,**options)


class OcrPageText:
    """Word-based selection over the unchanged PDF image."""
    def __init__(self,record):
        self.record=record
        self.words=[]
        parts=[];position=0;previous=None
        for item in record['words']:
            if previous is not None:
                separator=' ' if item['line']==previous else '\n'
                parts.append(separator);position+=len(separator)
            start=position;parts.append(item['text']);position+=len(item['text'])
            self.words.append((start,position,QRectF(*item['bbox'])))
            previous=item['line']
        self.text=''.join(parts)

    def selection(self,start,end):
        boxes=[r for a,b,r in self.words if a<end and b>start]
        return EpubSelection(self.text[start:end],merge_text_rectangles(boxes),start,end)

    def select_points(self,start,end):
        if not self.words or abs(start.x()-end.x())+abs(start.y()-end.y())<2:return EpubSelection()
        def nearest(point):
            def distance(item):
                r=item[2]
                dx=max(r.left()-point.x(),0,point.x()-r.right())
                dy=max(r.top()-point.y(),0,point.y()-r.bottom())
                return dx*dx+dy*dy
            return min(self.words,key=distance)
        a,b=nearest(start),nearest(end)
        return self.selection(min(a[0],b[0]),max(a[1],b[1]))

    def search(self,query):
        if not query.split():return []
        pattern=re.compile(r'\s+'.join(re.escape(w) for w in query.split()),re.I)
        return [self.selection(m.start(),m.end()) for m in pattern.finditer(self.text)]


class OcrPdfDocument:
    def __init__(self,native,pages):
        self.native,self.ocr_pages=native,pages

    def __getattr__(self,name):
        return getattr(self.native,name)

    def getSelection(self,page,start,end):
        if page in self.ocr_pages:return self.ocr_pages[page].select_points(start,end)
        return self.native.getSelection(page,start,end)

    def getAllText(self,page):
        if page in self.ocr_pages:
            text=self.ocr_pages[page]
            return text.selection(0,len(text.text))
        return self.native.getAllText(page)


def ocr_rawdict(record,page):
    """Produce the same glyph mapping contract used by adaptive PDF text."""
    import pymupdf
    blocks=[];current=None;rotation=record.get('rotation',0)
    for word in record['words']:
        group=word['line'][:2]
        if current is None or current['group']!=group:
            current={'type':0,'bbox':(0,0,page.cropbox.width,page.cropbox.height),'lines':[],'group':group}
            blocks.append(current)
        line_key=word['line'][2]
        if not current['lines'] or current['lines'][-1]['key']!=line_key:
            current['lines'].append({'key':line_key,'spans':[{'chars':[]}]})
        chars=current['lines'][-1]['spans'][0]['chars']
        x,y,w,h=word['bbox'];count=max(1,len(word['text']))
        if chars:chars.append({'c':' ','bbox':chars[-1]['bbox']})
        for i,c in enumerate(word['text']):
            if rotation==90:box=(x,y+h*(count-i-1)/count,w,h/count)
            elif rotation==180:box=(x+w*(count-i-1)/count,y,w/count,h)
            elif rotation==270:box=(x,y+h*i/count,w,h/count)
            else:box=(x+w*i/count,y,w/count,h)
            rect=pymupdf.Rect(box[0],box[1],box[0]+box[2],box[1]+box[3])*page.derotation_matrix
            chars.append({'c':c,'bbox':tuple(rect)})
    return {'blocks':blocks}


def run_ocr_process(executable,arguments,progress,timeout_ms=180000):
    process=QProcess();loop=QEventLoop();timer=QTimer();timer.setSingleShot(True)
    timed_out=[False]
    def timeout():
        timed_out[0]=True;process.kill()
    timer.timeout.connect(timeout)
    progress.canceled.connect(process.kill)
    process.finished.connect(loop.quit)
    process.errorOccurred.connect(lambda error:loop.quit() if error==QProcess.ProcessError.FailedToStart else None)
    process.start(executable,arguments);timer.start(timeout_ms)
    loop.exec();timer.stop()
    try:progress.canceled.disconnect(process.kill)
    except RuntimeError:pass
    if process.state()!=QProcess.ProcessState.NotRunning:
        process.kill();process.waitForFinished(3000)
    if progress.wasCanceled():raise ReadingCancelled()
    if timed_out[0]:raise ValueError('O OCR excedeu 3 minutos nesta página. Tente menor resolução ou outro modo de texto.')
    if process.exitStatus()!=QProcess.ExitStatus.NormalExit or process.exitCode()!=0 or process.error()==QProcess.ProcessError.FailedToStart:
        detail=bytes(process.readAllStandardError()).decode('utf-8',errors='replace')[-800:]
        raise ValueError('Falha no Tesseract. '+(detail or process.errorString()))
    data=bytes(process.readAllStandardOutput())
    if len(data)>32*1024*1024:raise ValueError('A resposta do OCR excedeu o limite desta página.')
    return data.decode('utf-8',errors='replace')
