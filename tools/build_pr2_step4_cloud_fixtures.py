"""Create two synthetic non-copyrighted cloud fixtures for Drive range tests."""
from __future__ import annotations

import io
from pathlib import Path
import zipfile

from PIL import Image, ImageDraw, ImageFont
import numpy as np


def build(output: Path):
    output.mkdir(parents=True, exist_ok=True)
    sheets=[]
    for i in range(6):
        rng=np.random.default_rng(202611220 + i)
        h,w=1350,950
        xs=np.arange(w)[None,:]
        ys=np.arange(h)[:,None]
        noise=rng.integers(0,55,(h,w),dtype=np.uint8).astype(np.int16)
        rgb=np.empty((h,w,3),dtype=np.uint8)
        rgb[:,:,0]=np.clip((xs//6+20*i+noise)%195+40,0,255)
        rgb[:,:,1]=np.clip((ys//7+15*i+noise)%195+25,0,255)
        rgb[:,:,2]=np.clip((xs//11+ys//12+23*i+noise)%180+60,0,255)
        img=Image.fromarray(rgb,'RGB')
        draw=ImageDraw.Draw(img)
        draw.rectangle((55,55,w-55,205),fill=(18,20,37))
        draw.text((90,110),f'Reader.ComiX 2 - DRIVE / PAGINA {i+1}',fill=(255,255,255),stroke_width=1)
        draw.rectangle((70,h-145,w-70,h-65),fill=(16,18,32))
        draw.text((100,h-120),f'AMOSTRA SINTETICA {i+1} / 6',fill=(250,240,140))
        bio=io.BytesIO()
        img.save(bio,format='JPEG',quality=87,subsampling=0)
        sheets.append(bio.getvalue())
    cbz=output/'CBZ_drive_remoto_PR2_4.cbz'
    with zipfile.ZipFile(cbz,'w',compression=zipfile.ZIP_STORED) as target:
        for i, page in enumerate(sheets):
            target.writestr(f'capitulo/pg_{i+1:02}.jpg',page)
    try:
        import pymupdf
        pdf=output/'PDF_drive_remoto_PR2_4.pdf'
        document=pymupdf.open()
        for i, page in enumerate(sheets):
            sheet=document.new_page(width=475,height=675)
            sheet.insert_image(sheet.rect,stream=page)
        document.save(str(pdf),garbage=4,deflate=True)
        document.close()
        return cbz,pdf
    except ImportError:
        return (cbz,)


if __name__=='__main__':
    files=build(Path(__file__).resolve().parents[1]/'samples')
    for path in files:
        print(path.name,path.stat().st_size)
