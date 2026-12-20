"""PERF-005: real ComicCoverTask batch with deterministic synthetic JPEG covers.

The comparison reference is the decoded original JPEG, resized using Pillow
Lanczos. Qt scaling can differ from Pillow even for lossless PNG, so PSNR is
a cross-implementation quality indicator, not a codec-only PSNR.
"""
import argparse
from io import BytesIO
import json
import math
from pathlib import Path
import random
import statistics
import sys
import tempfile
import time
from zipfile import ZipFile, ZipInfo, ZIP_STORED

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat


def make_fixture(path, n=12):
    rng = random.Random(211005)
    path.parent.mkdir(parents=True, exist_ok=True)
    dims = [(1200, 1800), (1600, 2400), (1700, 1000), (1400, 2000)]
    with ZipFile(path, 'w') as z:
        for i in range(n):
            w, h = dims[i % len(dims)]
            base = Image.new('RGB', (w, h), ((39+i*17)%235, (83+i*31)%235, (150+i*7)%235))
            if i % 3 != 0:
                noise = Image.frombytes('L', (w,h), rng.randbytes(w*h)).convert('RGB')
                base = Image.blend(base, noise, .25 if i%3 == 1 else .55)
            d = ImageDraw.Draw(base)
            for row in range(4):
                x0, y0, x1, y1 = w//14, h*row//4+h//32, w-w//14, h*(row+1)//4-h//32
                d.rectangle((x0,y0,x1,y1), outline=(235,235,240), width=7)
                d.ellipse((x0+w//10,y0+h//32,x0+w//2,y1-h//32), fill=(210,172,87), outline=(20,20,20), width=4)
                for j in range(10):
                    xx=x0+w//2+j*w//35
                    d.line((xx,y0+10,xx-w//12,y1-10), fill=(30,30,40), width=3)
            font = ImageFont.load_default(size=max(34,w//13))
            small = ImageFont.load_default(size=max(26,w//24))
            d.rectangle((20,30,w-20,h//7), fill=(20,20,20))
            d.text((45,55),f'COMIX TEST {i+1:02d}',font=font,fill='white')
            d.text((45,h//7+20),'TEXT • 1280 X 800',font=small,fill=(255,255,255),stroke_width=1,stroke_fill=(0,0,0))
            b = BytesIO()
            base.save(b, 'JPEG', quality=92)
            info = ZipInfo(f'cover-{i+1:02d}.jpg',(2020,1,1,0,0,0))
            info.compress_type=ZIP_STORED
            z.writestr(info,b.getvalue())


def compare_quality(source_bytes, emitted):
    with Image.open(BytesIO(source_bytes)) as original, Image.open(emitted) as output:
        out = output.convert('RGB')
        w,h = original.size
        expected_ratio = min(300/w, 400/h)
        expected = (w*expected_ratio,h*expected_ratio)
        if max(abs(out.width-expected[0]),abs(out.height-expected[1])) > 1:
            raise AssertionError(f'Wrong output size: {out.size}, expected {expected}')
        reference = original.convert('RGB').resize(out.size, Image.Resampling.LANCZOS)
        diff = ImageStat.Stat(ImageChops.difference(out,reference))
        mse = statistics.mean(x*x for x in diff.rms)
        psnr = 100.0 if mse == 0 else 10*math.log10(255*255/mse)
        return out.size, statistics.mean(diff.mean), psnr, output.format


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path,nargs='?')
    p.add_argument('fixture',type=Path,nargs='?')
    p.add_argument('--make-fixture',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    if a.make_fixture:
        make_fixture(a.make_fixture)
        print(f'Created {a.make_fixture} ({a.make_fixture.stat().st_size} bytes)')
        return
    if not a.root or not a.fixture:
        p.error('root and fixture required unless --make-fixture')
    sys.path.insert(0,str(a.root.resolve()))
    from PySide6.QtWidgets import QApplication
    from reader_comix.ui.cover_workers import ComicCoverTask,CoverResultSignal
    app=QApplication([])
    records=[]
    with tempfile.TemporaryDirectory(prefix='covers005-') as td:
        folder=Path(td)
        covers=folder/'cache'
        covers.mkdir()
        with ZipFile(a.fixture) as fixture:
            inputs=[]
            for name in fixture.namelist():
                data=fixture.read(name)
                cbz=folder/(Path(name).stem+'.cbz')
                with ZipFile(cbz,'w') as comic:
                    comic.writestr('page-1.jpg',data)
                inputs.append((cbz,data))
        if not inputs:
            raise ValueError('Empty fixture')
        sink=CoverResultSignal()
        signals=[]
        sink.ready.connect(lambda *args: signals.append(args))
        started=time.perf_counter()
        for cbz,data in inputs:
            signals.clear()
            t=time.perf_counter()
            ComicCoverTask(7,str(cbz),'fixture:1',covers,sink).run()
            elapsed=(time.perf_counter()-t)*1000
            if len(signals)!=1:
                raise AssertionError(f'Expected one completion signal: {signals}')
            generation,source,stamp,result,error,count=signals[0]
            if (generation,source,stamp,count)!=(7,str(cbz),'fixture:1',1) or error or not result:
                raise AssertionError(f'ComicCoverTask failed: {signals}')
            output=Path(result)
            if output.parent!=covers or not output.is_file() or output.suffix.lower() not in ('.png','.jpg','.jpeg'):
                raise AssertionError(f'Invalid output path: {result}')
            records.append({'source':cbz.name,'output':str(output),'worker_ms':elapsed,'bytes':output.stat().st_size})
        worker_total_ms=(time.perf_counter()-started)*1000
        for record,(_cbz,data) in zip(records,inputs):
            dims,mae,psnr,fmt=compare_quality(data,Path(record.pop('output')))
            record.update(dimensions=dims,mae=mae,psnr_db=psnr,format=fmt)
    metrics={
        'cover_bytes_total':sum(r['bytes'] for r in records),
        'cover_bytes_median':statistics.median(r['bytes'] for r in records),
        'worker_total_ms':worker_total_ms,
        'worker_cover_median_ms':statistics.median(r['worker_ms'] for r in records),
        'worker_cover_max_ms':max(r['worker_ms'] for r in records),
        'quality_mae_mean':statistics.mean(r['mae'] for r in records),
        'quality_psnr_db_mean':statistics.mean(r['psnr_db'] for r in records),
        'quality_psnr_db_min':min(r['psnr_db'] for r in records)
    }
    result={'count':len(records),'reference':'Pillow Lanczos from original decoded JPEG','records':records,'metrics':metrics}
    if a.out:
        a.out.parent.mkdir(parents=True,exist_ok=True)
        a.out.write_text(json.dumps(result,indent=2),'utf8')
    print('BENCH_METRICS '+json.dumps(metrics))
    print(f'Verified {len(records)} successful covers: dimensions, decoded format and reference quality; formats={sorted({r["format"] for r in records})}')


if __name__=='__main__':
    main()
