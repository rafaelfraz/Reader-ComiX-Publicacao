"""Non-destructive image filters used by the reader."""

from PySide6.QtGui import QImage, QPixmap



def filter_pixmap(pixmap, mode, strength=100):
    """Efeitos reversíveis: nunca grava no arquivo de origem."""
    if mode == 'original' or strength == 0:
        return pixmap
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
    qimage = pixmap.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
    image = Image.frombytes('RGBA', (qimage.width(), qimage.height()), bytes(qimage.constBits()),
                            'raw', 'RGBA', qimage.bytesPerLine(), 1)
    rgb = image.convert('RGB')
    if mode == 'dark':
        processed = ImageOps.invert(rgb)
    elif mode == 'bw':
        processed = ImageEnhance.Contrast(ImageOps.grayscale(rgb)).enhance(1.5).convert('RGB')
    elif mode == 'sepia':
        processed = ImageOps.colorize(ImageOps.grayscale(rgb), '#281b10', '#f3dfb7')
    elif mode == 'vivid':
        processed = ImageEnhance.Contrast(ImageEnhance.Color(rgb).enhance(1.5)).enhance(1.12)
    elif mode == 'sharp':
        processed = rgb.filter(ImageFilter.UnsharpMask(radius=1.5, percent=150, threshold=3))
    else:
        return pixmap
    result = Image.blend(rgb, processed, max(0, min(100, strength)) / 100).convert('RGBA')
    result.putalpha(image.getchannel('A'))
    raw = result.tobytes()
    return QPixmap.fromImage(QImage(raw, result.width, result.height, result.width * 4,
                                    QImage.Format.Format_RGBA8888).copy())
