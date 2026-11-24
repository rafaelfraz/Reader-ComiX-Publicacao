"""Conservative layout policy for PDFs mixing born-digital text, raster scans and figures.

No external writes. Every unrepresentable visual region is retained as an
image or explicitly marked as a facsimile; extraction never guesses structure
for tables or complex illustrations. This module deliberately has no Qt import.
"""
from dataclasses import dataclass
from io import BytesIO
from math import isfinite


@dataclass(frozen=True)
class Segment:
    kind: str  # native, ocr, image, table
    bbox: tuple
    value: object


def _box(value):
    try:
        values = tuple(float(n) for n in value)
    except (TypeError, ValueError, OverflowError):
        return None
    if len(values) != 4 or not all(isfinite(n) for n in values):
        return None
    if values[2] <= values[0] or values[3] <= values[1]:
        return None
    return values


def overlap_fraction(a, b):
    """Fraction of first rectangle covered by the second; both are xyxy."""
    a, b = _box(a), _box(b)
    if not a or not b:
        return 0.0
    intersection = max(0, min(a[2],b[2])-max(a[0],b[0])) * max(0,min(a[3],b[3])-max(a[1],b[1]))
    return intersection/max(1e-6, (a[2]-a[0])*(a[3]-a[1]))


def native_text_rectangles(blocks, rotation=None):
    """Use actual glyph spans, not whole page-sized text blocks, to suppress duplicate OCR."""
    positions=[]
    for block in blocks:
        if block.get('type') != 0:
            continue
        for line in block.get('lines',[]):
            for span in line.get('spans',[]):
                if not any(c.get('c','').strip() for c in span.get('chars',())):
                    continue
                try:
                    from pymupdf import Rect
                    box = Rect(span['bbox'])
                    if rotation is not None:
                        box *= rotation
                    safe = _box(tuple(box))
                    if safe:
                        positions.append(safe)
                except (ValueError, TypeError, KeyError):
                    continue
    return positions


def unrepresented_ocr(record, native_rectangles):
    """Return a new OCR record with words already represented by native text removed.

    Never mutate cached OCR. The comparison is geometrical because OCR may
    contain spelling errors or a different Unicode normalization.
    """
    if not isinstance(record, dict) or not isinstance(record.get('words'),list):
        return None
    remaining=[]
    for word in record['words'][:20000]:
        try:
            x,y,w,h = map(float,word['bbox'])
        except (TypeError, ValueError, KeyError, OverflowError):
            continue
        rect=(x,y,x+w,y+h)
        if _box(rect) is None:
            continue
        if any(overlap_fraction(rect, native) >= .52 for native in native_rectangles):
            continue
        remaining.append(word)
    return dict(record,words=remaining)


def table_boxes(page):
    """Find obvious ruled tables, if supported; do not treat normal columns as tables."""
    if not hasattr(page,'find_tables'):
        return []
    # Finding tables is relatively expensive; plain text and simple image
    # pages do not need it. 4 vector paths is a conservative early bound.
    try:
        if len(page.get_drawings()) < 4:
            return []
        results=[]
        for table in page.find_tables().tables[:30]:
            if (int(table.row_count)>=2 and int(table.col_count)>=2
                    and _box(table.bbox)):
                results.append(_box(table.bbox))
        return results
    except (RuntimeError, ValueError, TypeError, AttributeError):
        return []


def complex_vector_art(page, excluded_regions=()):
    """Signal pages with large vector drawings that rawdict cannot represent.

    Ignore vector strokes already contained inside detected table crops. When
    uncertain, keep a page facsimile instead of losing diagrams/charts.
    """
    try:
        rectangles=[]
        for drawing in page.get_drawings()[:500]:
            box=_box(drawing.get('rect'))
            if not box:
                continue
            cx=(box[0]+box[2])/2;cy=(box[1]+box[3])/2
            if any(t[0]-2 <= cx <= t[2]+2 and t[1]-2 <= cy <= t[3]+2 for t in excluded_regions):
                continue
            rectangles.append(box)
        if len(rectangles)<6:
            return False
        x0=min(b[0] for b in rectangles);y0=min(b[1] for b in rectangles)
        x1=max(b[2] for b in rectangles);y1=max(b[3] for b in rectangles)
        area=(x1-x0)*(y1-y0)
        return area>=.035*max(1,page.rect.width*page.rect.height)
    except (RuntimeError, TypeError, ValueError):
        return False


def split_native_lines(block, excluded_regions):
    """Retain lines outside tables even if PyMuPDF groups them in a table block."""
    if block.get('type') != 0 or not excluded_regions:
        return [block]
    result=[]
    for line in block.get('lines',()):
        bounds=_box(line.get('bbox'))
        if not bounds:
            continue
        if any(overlap_fraction(bounds,table) >= .56 for table in excluded_regions):
            continue
        result.append(dict(block,lines=[line],bbox=bounds))
    return result


def full_page_raster(blocks, width, height):
    """Identify one giant raster; it is not an ordinary illustration."""
    area=max(1,width*height)
    for block in blocks:
        if block.get('type')==1:
            box=_box(block.get('bbox'))
            if box and overlap_fraction((0,0,width,height),box) >= .86:
                return block
    return None


def illustrated_scan(image_bytes):
    """Detect substantial photographic/colored content in a page-sized scan.

    False positives deliberately prefer an intact facsimile over silently
    discarding a photo. A clean black-on-white text scan stays reflowable.
    """
    if not image_bytes:
        return False
    try:
        from PIL import Image
        with Image.open(BytesIO(image_bytes)) as original:
            original.thumbnail((128,128))
            rgb=original.convert('RGB')
            pixels=(rgb.get_flattened_data() if hasattr(rgb,'get_flattened_data') else rgb.getdata())
            total=0;colored=0;midtone=0
            for r,g,b in pixels:
                total+=1
                if max(r,g,b)-min(r,g,b)>44 and 35 < max(r,g,b) < 251:
                    colored+=1
                if 60 <= min(r,g,b) <= 194 and max(r,g,b)-min(r,g,b)<18:
                    midtone+=1
        return colored/max(total,1) > .028 or midtone/max(total,1) > .23
    except (OSError, ValueError, TypeError, ImportError):
        # Cannot determine that it is safe to discard a large unknown raster.
        return True


def text_only_raster(image_bytes):
    """Only remove a picture if it is confidently a white paper text crop.

    Gray photographs, charts, colorful areas or unknown image formats remain
    visible as a deliberate fallback to avoid silent loss of information.
    """
    if not image_bytes:
        return False
    try:
        from PIL import Image
        with Image.open(BytesIO(image_bytes)) as original:
            original.thumbnail((128,128))
            total=white=dark=colored=midtone=0
            rgb=original.convert('RGB')
            pixels=(rgb.get_flattened_data() if hasattr(rgb,'get_flattened_data') else rgb.getdata())
            for r,g,b in pixels:
                total+=1
                spread=max(r,g,b)-min(r,g,b)
                white+=min(r,g,b)>=235
                dark+=max(r,g,b)<=80
                colored+=spread>30
                midtone+=80 < min(r,g,b) < 220
        return (total>0 and white/total >= .82 and dark/total <= .13
                and colored/total <= .012 and midtone/total <= .13)
    except (OSError, ValueError, TypeError, ImportError):
        return False


def merge_segments(native_blocks, ocr_paragraphs, tables=(), skip_full_page=False, width=0, height=0):
    """Merge visual and text content in source position; table text is excluded.

    The caller retains original bounding rectangles for source annotations.
    Text blocks are kept as objects to preserve native glyph coordinates.
    """
    segments=[]
    for block in native_blocks:
        if block.get('type')==1:
            box=_box(block.get('bbox'))
            if not box or any(overlap_fraction(box,t)>.7 for t in tables):
                continue
            if skip_full_page and overlap_fraction((0,0,width,height),box) >= .86:
                continue
            # A small image made almost entirely of printed words can be
            # replaced by OCR paragraphs. Never apply this to photographs.
            if (any(overlap_fraction((p.bbox[0],p.bbox[1],p.bbox[2],p.bbox[3]),box)>.85
                    for p in ocr_paragraphs)
                    and text_only_raster(block.get('image',b''))):
                continue
            segments.append(Segment('image',box,block))
        elif block.get('type')==0:
            for part in split_native_lines(block,tables):
                box=_box(part.get('bbox'))
                if box:
                    segments.append(Segment('native',box,part))
    for paragraph in ocr_paragraphs:
        x0,y0,x1,y1=paragraph.bbox  # ReflowParagraph uses xyxy bbox.
        box=_box((x0,y0,x1,y1))
        if box:
            if any(overlap_fraction(box,t)>.58 for t in tables):
                continue
            segments.append(Segment('ocr',box,paragraph))
    for table in tables:
        segments.append(Segment('table',table,table))
    # Bandwise two-column reading order (same general strategy as Passo 2):
    # full-width titles and tables split bands to avoid left/right mixing.
    mid=width/2
    ordered=[];band=[]
    def flush():
        if not band:
            return
        left=[s for s in band if s.bbox[2] <= mid+8]
        right=[s for s in band if s.bbox[0] >= mid-8]
        if left and right and len(left)+len(right)==len(band):
            ordered.extend(sorted(left,key=lambda s:(s.bbox[1],s.bbox[0])))
            ordered.extend(sorted(right,key=lambda s:(s.bbox[1],s.bbox[0])))
        else:
            ordered.extend(sorted(band,key=lambda s:(s.bbox[1],s.bbox[0])))
        band.clear()
    for segment in sorted(segments,key=lambda s:(s.bbox[1],s.bbox[0])):
        if segment.bbox[0] < mid-8 and segment.bbox[2] > mid+8:
            flush();ordered.append(segment)
        else:
            band.append(segment)
    flush()
    return ordered


# The PDF's *logical* reading order may be linear (entire left column, then
# entire right column), yet the GUI should keep two columns side by side when
# there is enough space.  Qt QTextDocument supports HTML tables but not modern
# CSS grid/flex layout, so use a simple table as the visual container.  The
# source Segment objects keep their original PDF coordinate mappings.
COLUMN_TABLE_START = ('<table width="100%" border="0" cellspacing="0" cellpadding="3">'
                      '<tr><td width="50%" valign="top">')
COLUMN_TABLE_MIDDLE = '</td><td width="50%" valign="top">'
COLUMN_TABLE_END = '</td></tr></table>'


def column_layout_stream(segments, page_width):
    """Yield regular segments or markup delimiters for genuine two-column text.

    Preserve linear source order: all left paragraphs precede all right
    paragraphs in the QTextDocument.  Images, tables and full-width headings
    always interrupt a column region.  Short decorative labels are not enough
    to trigger two-column mode, and uncertain layouts stay linear.
    """
    try:
        width = float(page_width)
    except (TypeError, ValueError, OverflowError):
        width = 0
    if not isfinite(width) or width <= 0:
        yield from segments
        return
    middle = width / 2.0

    def side(segment):
        if segment.kind not in ('native', 'ocr'):
            return None
        box = _box(segment.bbox)
        if not box:
            return None
        # A measurable center gutter makes it less likely that a wide
        # paragraph, text wrapping around a photo, or a title is mistaken for
        # a half-column.  We still accept words whose border is close to mid.
        if box[2] <= middle - 4:
            return 'left'
        if box[0] >= middle + 4:
            return 'right'
        return None

    index = 0
    while index < len(segments):
        if side(segments[index]) is None:
            yield segments[index]
            index += 1
            continue
        stop = index
        while stop < len(segments) and side(segments[stop]) is not None:
            stop += 1
        run = segments[index:stop]
        # A centered or left-aligned page heading may sit wholly to the left
        # of the midpoint.  Do not accidentally squeeze it into the first
        # column just because it shares that x range.
        earliest_right = min((s.bbox[1] for s in run if side(s) == 'right'), default=None)
        while len(run) > 1 and earliest_right is not None:
            first, next_item = run[0], run[1]
            if (side(first) == 'left' and
                    first.bbox[3] <= earliest_right - 20 and
                    first.bbox[3] <= next_item.bbox[1] - 15):
                yield first
                run = run[1:]
            else:
                break
        left = [s for s in run if side(s) == 'left']
        right = [s for s in run if side(s) == 'right']
        if len(left) >= 2 and len(right) >= 2:
            # A true two-column region has concurrent vertical spans, not a
            # block of text in the upper left and unrelated notes below right.
            left_top = min(s.bbox[1] for s in left)
            left_bottom = max(s.bbox[3] for s in left)
            right_top = min(s.bbox[1] for s in right)
            right_bottom = max(s.bbox[3] for s in right)
            intersection = min(left_bottom, right_bottom) - max(left_top, right_top)
            smaller = min(left_bottom-left_top, right_bottom-right_top)
            if intersection > 0 and intersection >= .30 * smaller:
                yield COLUMN_TABLE_START
                yield from left
                yield COLUMN_TABLE_MIDDLE
                yield from right
                yield COLUMN_TABLE_END
                index = stop
                continue
        yield from run
        index = stop
