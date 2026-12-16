"""Validate the installed dependencies, including the local language packs."""
from pathlib import Path
import importlib
import subprocess
import tempfile

from .formats.bundled_tools import app_tools_candidates

def verify_bundle():
    for name in ('PySide6.QtPdf', 'reader_comix.legacy_app', 'pymupdf', 'rarfile',
                 'googleapiclient.discovery', 'google_auth_oauthlib.flow', 'keyring.backends.Windows'):
        importlib.import_module(name)
    from PIL import Image, ImageDraw
    from .formats.comic import configure_rar_backend

    sevenzip, = app_tools_candidates('sevenzip')
    tesseract, = app_tools_candidates('tesseract')
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    def output(*args):
        return subprocess.check_output(args, text=True, encoding='utf-8', errors='replace',
                                       timeout=35, creationflags=flags)

    if 'Rar' not in output(str(sevenzip), 'i'):
        raise RuntimeError('O extrator não oferece o formato RAR.')
    configure_rar_backend()
    languages = set(output(str(tesseract), '--list-langs').splitlines())
    if not {'por', 'eng'} <= languages:
        raise RuntimeError('Faltam dados do OCR em português ou inglês.')
    with tempfile.TemporaryDirectory() as directory:
        sample = Path(directory) / 'ocr.png'
        image = Image.new('RGB', (500, 90), 'white')
        ImageDraw.Draw(image).text((15, 10), 'READER 123', fill='black', font_size=48)
        image.save(sample)
        if '123' not in output(str(tesseract), str(sample), 'stdout', '-l', 'por+eng', '--psm', '7'):
            raise RuntimeError('O OCR não reconheceu o texto de controle.')
    return 0
