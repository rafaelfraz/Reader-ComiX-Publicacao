"""PERF-006: mixed-compression CBZ open, sequential and local-random reads."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import random
import statistics
import sys
import time
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo, ZIP_STORED, ZIP_DEFLATED


def make_fixture(path):
    from PIL import Image, ImageDraw, ImageFont
    rng=random.Random(211006)
    path.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(path,'w') as z:
        for i in range(300):
            w,h=800,1200
            image=Image.new('RGB',(w,h),((i*17)%256,(i*29)%256,(i*43)%256))
            # Varied textured/flat JPEG products; every page carries distinct text.
            if i%4==0:
                noise=Image.frombytes('L',(w,h),rng.randbytes(w*h)).convert('RGB')
                image=Image.blend(image,noise,.35)
            d=ImageDraw.Draw(image)
            for j in range(8):
                d.rectangle((30,j*h//8+8,w-30,(j+1)*h//8-8),
                            outline=(255-i%256,220,200),width=4)
                d.ellipse((w//5,j*h//8+14,w*4//5,(j+1)*h//8-14),outline=(20,20,20),width=3)
            d.text((50,50),f'READER PAGE {i+1:03d}',font=ImageFont.load_default(size=30),
                   fill='white',stroke_width=2,stroke_fill='black')
            buf=BytesIO()
            image.save(buf,'JPEG',quality=88)
            zi=ZipInfo(f'page-{i+1:03d}.jpg',(2020,1,1,0,0,0))
            zi.compress_type=ZIP_STORED if i%2==0 else ZIP_DEFLATED
            z.writestr(zi,buf.getvalue(),compresslevel=6)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path,nargs='?')
    p.add_argument('fixture',type=Path,nargs='?')
    p.add_argument('--make-fixture',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    if a.make_fixture:
        make_fixture(a.make_fixture)
        print(f'Fixture {a.make_fixture}: {a.make_fixture.stat().st_size} bytes')
        return
    if not a.root or not a.fixture:
        p.error('root and fixture required unless --make-fixture')
    sys.path.insert(0,str(a.root.resolve()))
    from reader_comix.formats.comic import ComicArchive
    with ZipFile(a.fixture) as reference:
        entries=sorted(reference.infolist(),key=lambda x:x.filename)
        if len(entries)!=300 or {e.compress_type for e in entries}!={ZIP_STORED,ZIP_DEFLATED}:
            raise AssertionError('Need 300 pages and both stored and deflate')
        names=[e.filename for e in entries]
        expected=[reference.read(e) for e in entries]
    def check(book):
        if [e.filename for e in book.pages]!=names:
            raise AssertionError('Archive page order/count mismatch')
    opening=[]
    for _ in range(20):
        started=time.perf_counter()
        book=ComicArchive(str(a.fixture))
        elapsed=(time.perf_counter()-started)*1000
        try:
            check(book)
            opening.append(elapsed)
        finally:
            book.close()
    base=list(range(0,300,3))
    random.Random(211006).shuffle(base)
    sequential=list(range(300))
    # Seeded order of local triplets; repeated neighbor turns as in reader
    # backtracking. Twelve accesses per group, 1200 requested pages.
    local=[x+i for x in base for i in [0,1,0,1,2,1]*2]
    metrics={'archive_open_median_ms':statistics.median(opening),'archive_open_max_ms':max(opening)}
    details={}
    for label,indices in [('sequential',sequential),('local_random',local)]:
        book=ComicArchive(str(a.fixture))
        check(book)
        count=[0]
        original_open=ZipFile.open
        def counted_open(self,*args,**kwargs):
            count[0]+=1
            return original_open(self,*args,**kwargs)
        times=[]
        try:
            with patch.object(ZipFile,'open',counted_open):
                for index in indices:
                    tick=time.perf_counter()
                    data=book.read_page_bytes(index)
                    times.append((time.perf_counter()-tick)*1000)
                    # Full data check occurs after timed read, independently of
                    # candidate API and outside the per-page time.
                    if data!=expected[index]:
                        raise AssertionError(f'Wrong data at page {index+1}')
        finally:
            book.close()
        metrics.update({label+'_read_total_ms':sum(times), label+'_read_median_ms':statistics.median(times),
                         label+'_archive_open_calls':count[0]})
        details[label]={'reads_verified':len(indices),'archive_open_calls':count[0],
                        'read_total_ms':sum(times),'read_median_ms':statistics.median(times)}
    result={'pages':len(entries),'opening_runs':len(opening),
            'stored_pages':sum(e.compress_type==ZIP_STORED for e in entries),
            'deflate_pages':sum(e.compress_type==ZIP_DEFLATED for e in entries),
            'details':details,'metrics':metrics}
    if a.out:
        a.out.parent.mkdir(parents=True,exist_ok=True)
        a.out.write_text(json.dumps(result,indent=2),'utf8')
    print('BENCH_METRICS '+json.dumps(metrics))
    print('Verified 20 opens, 300 sequential and 1200 local-random reads byte-for-byte')


if __name__=='__main__':
    main()
