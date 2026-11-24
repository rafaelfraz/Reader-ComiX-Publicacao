"""Paper-background policy for reflowable text, never raster images.

QTextDocument may have white body/frame, paragraph and span backgrounds from
XHTML/CSS. Filling QPixmap black cannot hide these author-supplied brushes.
Keep each original brush for reversible switches and change only near-white
neutral paper; colored panels and image formats remain unchanged.
"""

from PySide6.QtGui import QColor, QBrush, QTextCursor, QTextFormat


def is_light_paper(color):
    """Only white/nearly-white *neutral* surfaces, never colored artwork."""
    if not color.isValid() or color.alpha() == 0:
        return False
    channels = (color.red(), color.green(), color.blue())
    return min(channels) >= 240 and max(channels) - min(channels) <= 10


def themed_background(brush, dark):
    """Return unchanged brush except on dark paper for a white solid brush."""
    if not dark or brush is None:
        return brush
    if brush.style() != QBrush(QColor('white')).style():
        return brush
    if is_light_paper(brush.color()):
        return QBrush(QColor('#000000'))
    return brush


def _original_brush(fmt):
    if fmt.hasProperty(QTextFormat.Property.BackgroundBrush):
        return QBrush(fmt.background())
    return None


def _apply_brush(fmt, brush):
    if brush is None:
        fmt.clearBackground()
    else:
        fmt.setBackground(brush)


def capture_backgrounds(doc):
    """Save author backgrounds from the original document before restyling."""
    root = doc.rootFrame()
    doc.cmx_background_root = _original_brush(root.frameFormat())
    frames = []
    def collect(parent):
        for frame in parent.childFrames():
            frames.append((frame, _original_brush(frame.frameFormat())))
            collect(frame)
    collect(root)
    doc.cmx_background_frames = frames
    blocks, spans = [], []
    block = doc.begin()
    while block.isValid():
        blocks.append((block.position(), _original_brush(block.blockFormat())))
        fragment = block.begin()
        while not fragment.atEnd():
            part = fragment.fragment()
            if part.isValid() and not part.charFormat().isImageFormat():
                spans.append((part.position(), part.length(),
                              _original_brush(part.charFormat())))
            fragment += 1
        block = block.next()
    doc.cmx_background_blocks = blocks
    doc.cmx_background_spans = spans


def recolor_paper(doc, background):
    """Recolor only page/paper surfaces, keeping image pixels and colored CSS."""
    if not hasattr(doc, 'cmx_background_root'):
        capture_backgrounds(doc)
    dark = QColor(background).name() == '#000000'
    root = doc.rootFrame()
    frame_format = root.frameFormat()
    # Only the document paper is switched; an authored coloured page is kept.
    # A transparent/unstyled root uses the selected reader paper color.
    original_root = doc.cmx_background_root
    brush = themed_background(original_root, dark)
    frame_format.setBackground(brush if brush is not None else QBrush(QColor(background)))
    root.setFrameFormat(frame_format)

    # Child frames include nested tables and blocks represented by frames.
    for frame, original in doc.cmx_background_frames:
        fmt = frame.frameFormat()
        _apply_brush(fmt, themed_background(original, dark))
        frame.setFrameFormat(fmt)

    cursor = QTextCursor(doc)
    cursor.beginEditBlock()
    for position, original in doc.cmx_background_blocks:
        block = doc.findBlock(position)
        if not block.isValid():
            continue
        fmt = block.blockFormat()
        _apply_brush(fmt, themed_background(original, dark))
        cursor.setPosition(position)
        cursor.setBlockFormat(fmt)
    for position, length, original in doc.cmx_background_spans:
        cursor.setPosition(position)
        cursor.setPosition(position + length, QTextCursor.MoveMode.KeepAnchor)
        fmt = cursor.charFormat()
        _apply_brush(fmt, themed_background(original, dark))
        # mergeCharFormat cannot clear an earlier CSS background property;
        # apply a full copy of the fragment's existing format instead.
        cursor.setCharFormat(fmt)
    cursor.endEditBlock()
