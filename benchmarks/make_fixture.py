"""Produce a deterministic synthetic CBZ fixture; no copyrighted images."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_STORED
from io import BytesIO
import argparse
import hashlib
from PIL import Image, ImageDraw


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path)
    p.add_argument('--pages', type=int, default=100)
    p.add_argument('--width', type=int, default=2000)
    p.add_argument('--height', type=int, default=3000)
    a = p.parse_args()
    if not 1 <= a.pages <= 1000 or not 64 <= a.width <= 6000 or not 64 <= a.height <= 6000:
        p.error('Invalid sizes')
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(a.out, 'w') as z:
        for i in range(a.pages):
            image = Image.new('RGB', (a.width, a.height), (240, 230, 220))
            d = ImageDraw.Draw(image)
            for j in range(16):
                y1, y2 = j*a.height//16, (j+1)*a.height//16
                d.rectangle((0,y1,a.width,y2), fill=((i*17+j*13)%256,(i*37+j*29)%256,(i+j*41)%256))
                d.ellipse((a.width//4,y1,a.width*3//4,y2), fill=(240,240,240))
            d.text((a.width//3,a.height//2), f'PAGE {i+1}', fill='black')
            buf = BytesIO()
            image.save(buf, format='JPEG', quality=90)
            info = ZipInfo(f'page-{i+1}.jpg', (2020,1,1,0,0,0))
            info.compress_type = ZIP_STORED
            z.writestr(info, buf.getvalue())
    with a.out.open('rb') as f:
        print(f'{a.out}: {a.out.stat().st_size} bytes, sha256={hashlib.file_digest(f,"sha256").hexdigest()}')


if __name__ == '__main__':
    main()
