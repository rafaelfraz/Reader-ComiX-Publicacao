"""Optional PDF-007 acceleration. Unsupported batches use PyMuPDF."""
import os


def load_transform():
    if os.environ.get('CMX_PDF_NATIVE') != '1':
        return None
    try:
        from _pdf_geometry import transform
        return transform
    except (ImportError, OSError):
        return None


def span_boxes(items, rotation, transform):
    if transform is None or not 1 <= len(items) <= 65536:
        return None
    try:
        return transform([item['bbox'] for item in items], tuple(rotation))
    except (KeyError, ValueError, TypeError, OverflowError, RuntimeError):
        return None
