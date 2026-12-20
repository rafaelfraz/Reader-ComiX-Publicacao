"""Non-destructive dark-paper rendering for PDF pages, including OCR scans.

A native PDF can protect its embedded illustrations while recolouring neutral
paper and ink. A photographed/scanned page is different: its entire page is a
single raster. Only *when OCR words are available* do we apply a conservative
mask that darkens light, near-neutral paper and inverts the near-neutral ink
around the recognised words. We cannot guarantee preservation of monochrome
photographs embedded in a scan. Neither the source PDF nor OCR data is edited.
"""

from functools import lru_cache
from math import isfinite


def darken_neutral_paper(image, image_rectangles=()):
    """Invert near-neutral PDF paper/ink outside embedded raster rectangles."""
    from PIL import Image, ImageChops, ImageDraw, ImageOps
    source = image.convert('RGB')
    red, green, blue = source.split()
    top = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    bottom = ImageChops.darker(ImageChops.darker(red, green), blue)
    span = ImageChops.subtract(top, bottom)
    neutral = span.point(lambda x: 255 if x <= 8 else 0)
    if image_rectangles:
        draw = ImageDraw.Draw(neutral)
        for x0, y0, x1, y1 in image_rectangles:
            if x1 <= x0 or y1 <= y0:
                continue
            draw.rectangle((max(0, int(x0)-2), max(0, int(y0)-2),
                            min(source.width, int(x1)+2), min(source.height, int(y1)+2)),
                           fill=0)
    return Image.composite(ImageOps.invert(source), source, neutral)


def is_full_page_raster(image_rectangles, width, height):
    """True when embedded raster imagery covers almost the entire PDF page.

    A single scan normally occupies one image; tiled scans also exist. The
    coarse occupancy grid is used only for the *classification*, not for
    image transformations. Small illustrations never qualify.
    """
    if not image_rectangles or width <= 0 or height <= 0:
        return False
    page_area = float(width * height)
    if any(max(0, min(width, x1)-max(0, x0)) *
           max(0, min(height, y1)-max(0, y0)) >= page_area * 0.88
           for x0, y0, x1, y1 in image_rectangles):
        return True
    cells = 20
    occupied = set()
    for x0, y0, x1, y1 in image_rectangles:
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(width, x1), min(height, y1)
        if x1 <= x0 or y1 <= y0:
            continue
        # Count cells only when their centre falls within the image placement.
        for cy in range(max(0, int(y0 * cells / height)),
                        min(cells, int(y1 * cells / height) + 1)):
            my = (cy + 0.5) * height / cells
            if not y0 <= my <= y1:
                continue
            for cx in range(max(0, int(x0 * cells / width)),
                            min(cells, int(x1 * cells / width) + 1)):
                mx = (cx + 0.5) * width / cells
                if x0 <= mx <= x1:
                    occupied.add((cx, cy))
    return len(occupied) >= int(cells * cells * 0.90)


def scaled_ocr_word_rectangles(record, width, height, page_width, page_height):
    """Convert PDF-point OCR word boxes into raster coordinates defensively."""
    if not isinstance(record, dict) or not page_width or not page_height:
        return ()
    result = []
    for word in record.get('words', ())[:20000]:
        try:
            x, y, w, h = (float(v) for v in word['bbox'])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        # Negative and extreme coordinates from corrupt/incompatible OCR are ignored.
        if not all(isfinite(value) for value in (x, y, w, h)) or w <= 0 or h <= 0:
            continue
        x0 = max(0, x * width / page_width)
        y0 = max(0, y * height / page_height)
        x1 = min(width, (x + w) * width / page_width)
        y1 = min(height, (y + h) * height / page_height)
        if x0 < x1 and y0 < y1:
            result.append((x0, y0, x1, y1))
    return tuple(result)


def darken_scanned_paper(image, word_rectangles):
    """Darken light neutral scan paper and brighten OCR word strokes.

    Light neutral pixels (>190) are probably paper, so we darken them even
    outside the OCR words. Other pixels are altered *only* near recognized
    words. Coloured pixels are preserved. In a grayscale illustration,
    highlights matching paper may still change; users should choose Original
    for photograph-heavy pages.
    """
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps
    source = image.convert('RGB')
    if not word_rectangles:
        return source.copy()  # No OCR: do not guess and recolour whole-page photos.
    red, green, blue = source.split()
    darkest = ImageChops.darker(ImageChops.darker(red, green), blue)
    brightest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    chroma = ImageChops.subtract(brightest, darkest)
    neutral = chroma.point(lambda value: 255 if value <= 22 else 0)
    light_paper = darkest.point(lambda value: 255 if value >= 190 else 0)
    # A short stroke near white paper is likely printed ink even when OCR
    # missed that word. Do not brighten grayscale illustrations in bulk.
    vicinity = max(15, min(35, 2 * round(min(source.size) * .012) + 1))
    # Large MaxFilter/MinFilter kernels operate in O(pixels * kernel²)
    # with Pillow and can stall the Qt GUI for many seconds on scans.
    # Build *only the vicinity masks* at a reduced resolution. All final
    # pixel decisions and the compositing stay at the source resolution.
    # Small images retain the original full-resolution path for precision.
    reduction = 4 if min(source.size) >= 1000 else 1
    if reduction > 1:
        reduced_size = (max(1, (source.width + reduction - 1) // reduction),
                        max(1, (source.height + reduction - 1) // reduction))
        radius = max(3, round(vicinity / reduction))
        radius += (radius + 1) % 2  # Pillow needs an odd morphology kernel.
        reduced_paper = light_paper.resize(reduced_size, Image.Resampling.BOX)
        reduced_paper = reduced_paper.point(lambda v: 255 if v >= 128 else 0)
        near_paper = reduced_paper.filter(ImageFilter.MaxFilter(radius)).resize(
            source.size, Image.Resampling.NEAREST)
    else:
        near_paper = light_paper.filter(ImageFilter.MaxFilter(vicinity))
    dark_strokes = darkest.point(lambda value: 255 if value < 190 else 0)
    near_paper_ink = ImageChops.multiply(near_paper, dark_strokes)
    # White captions *inside* colour art must stay white. Morphological
    # closing bridges small holes without protecting white paper *outside*
    # the coloured block (which would leave an unwanted white halo).
    nearby_colour = chroma.point(lambda value: 255 if value >= 40 else 0)
    if reduction > 1:
        reduced_colour = nearby_colour.resize(reduced_size, Image.Resampling.BOX)
        reduced_colour = reduced_colour.point(lambda v: 255 if v >= 128 else 0)
        # Colour artwork may contain white captions much larger than small
        # letters. Close wider interior holes without altering the actual
        # full-resolution image or extending colour masks outside the art.
        colour_radius = max(radius, min(23, 2 * round(min(source.size) * .02 / reduction) + 1))
        nearby_colour = reduced_colour.filter(ImageFilter.MaxFilter(colour_radius))
        nearby_colour = nearby_colour.filter(ImageFilter.MinFilter(colour_radius)).resize(
            source.size, Image.Resampling.NEAREST)
    else:
        nearby_colour = nearby_colour.filter(ImageFilter.MaxFilter(vicinity))
        nearby_colour = nearby_colour.filter(ImageFilter.MinFilter(vicinity))
    text_regions = Image.new('L', source.size, 0)
    draw = ImageDraw.Draw(text_regions)
    pad = max(2, round(min(source.size) * .002))
    for x0, y0, x1, y1 in word_rectangles:
        draw.rectangle((max(0, int(x0)-pad), max(0, int(y0)-pad),
                        min(source.width, int(x1)+pad), min(source.height, int(y1)+pad)),
                       fill=255)
    # The OCR words are reliable anchors, while nearby paper rescues ink
    # the OCR missed. Protect white/gray details inside coloured artwork.
    possible_paper_or_ink = ImageChops.lighter(
        ImageChops.lighter(light_paper, text_regions), near_paper_ink)
    safe_mask = ImageChops.multiply(neutral, ImageChops.multiply(
        possible_paper_or_ink, ImageOps.invert(nearby_colour)))
    return Image.composite(ImageOps.invert(source), source, safe_mask)


@lru_cache(maxsize=128)
def original_pdf_image_rectangles(path, page_index, width, height):
    """Locate PDF image rectangles and scale them to the rendered dimensions."""
    try:
        import pymupdf
        with pymupdf.open(path) as document:
            page = document[page_index]
            bounds = page.rect
            if not bounds.width or not bounds.height:
                return ()
            sx, sy = width / bounds.width, height / bounds.height
            return tuple((r['bbox'][0] * sx, r['bbox'][1] * sy,
                          r['bbox'][2] * sx, r['bbox'][3] * sy)
                         for r in page.get_image_info(xrefs=False))
    except (ImportError, OSError, ValueError, IndexError, RuntimeError):
        # If the image placements are unknown, do not recolour photographs.
        return None


@lru_cache(maxsize=128)
def original_pdf_page_size(path, page_index):
    try:
        import pymupdf
        with pymupdf.open(path) as document:
            page = document[page_index]
            return page.rect.width, page.rect.height
    except (ImportError, OSError, ValueError, IndexError, RuntimeError):
        return None


def darken_pdf_image(image, path, index, ocr_record=None):
    """Qt-independent appearance policy; simplifies pixel-level regression tests."""
    boxes = original_pdf_image_rectangles(str(path), index, image.width, image.height)
    if boxes is None:
        return image.copy()
    if (is_full_page_raster(boxes, image.width, image.height)
            and isinstance(ocr_record, dict) and ocr_record.get('words')):
        size = original_pdf_page_size(str(path), index)
        if size:
            words = scaled_ocr_word_rectangles(
                ocr_record, image.width, image.height, size[0], size[1])
            if words:
                return darken_scanned_paper(image, words)
    return darken_neutral_paper(image, boxes)


def darken_pdf_pixmap(pixmap, path, index, ocr_record=None):
    """Render-only dark paper filter; PDF and saved OCR remain unchanged."""
    from PIL import Image
    from PySide6.QtGui import QImage, QPixmap
    qimg = pixmap.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
    rgba = Image.frombytes('RGBA', (qimg.width(), qimg.height()), bytes(qimg.constBits()),
                           'raw', 'RGBA', qimg.bytesPerLine(), 1)
    converted = darken_pdf_image(rgba.convert('RGB'), path, index, ocr_record)
    data = converted.tobytes()
    return QPixmap.fromImage(QImage(data, converted.width, converted.height,
                                   converted.width * 3, QImage.Format.Format_RGB888).copy())
