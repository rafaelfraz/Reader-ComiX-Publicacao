"""UI-independent reading control policies for Reader.ComiX 2.

These pure helpers are deliberately testable without a Qt display.
"""
import json

COMIC_FORMATS = ('.cbz', '.cbr', '.zip', '.rar')
TEXT_FORMATS = ('.pdf', '.epub')


def is_text_format(path):
    return str(path).lower().endswith(TEXT_FORMATS)


def visible_filter_modes(text_book):
    # Keep all legacy modes in SQLite, but do not expose deprecated UI options.
    return ('original', 'dark', 'bw', 'sepia', 'sharp') if text_book else ('original', 'bw', 'sepia', 'sharp')


def visible_reader_tiles(text_book):
    return (('double', 'filters', 'zoom', 'save', 'bookmark', 'search', 'page')
            if text_book else ('double', 'rtl', 'continuous', 'filters', 'zoom',
                               'save', 'bookmark', 'search', 'page'))


def wheel_zoom(current_scale, steps, min_scale=0.1, max_scale=4.0):
    """Add exactly three percentage points per physical wheel step."""
    return max(min_scale, min(max_scale, round(current_scale + .03 * steps, 8)))


def _same_rectangles(left, right, tolerance=1.6):
    if len(left) != len(right):
        return False
    try:
        return all(len(a) == 4 and len(b) == 4 and
                   all(abs(float(x) - float(y)) <= tolerance for x, y in zip(a, b))
                   for a, b in zip(left, right))
    except (TypeError, ValueError):
        return False


def same_highlight(fragment, anchor, rows):
    """Find same marked selection; unrelated overlaps must remain untouched."""
    page, text, boxes = fragment
    for row in rows:
        if row['kind'] != 'highlight' or row['text'].strip() != text.strip():
            continue
        stored_anchor = json.loads(row['anchor']) if row['anchor'] else None
        if anchor and stored_anchor:
            if all(anchor.get(k) == stored_anchor.get(k) for k in ('href','position','end')):
                return row
        if row['page'] == page and _same_rectangles(json.loads(row['rectangles']), boxes):
            return row
    return None
