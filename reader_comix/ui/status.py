"""Short presentation labels. Filesystem identities stay in model roles."""
import os
from pathlib import Path, PureWindowsPath
import re
import unicodedata

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtWidgets import QLabel


def _account_names():
    names = set()
    for key in ('USERNAME', 'USER', 'LOGNAME'):
        value = os.getenv(key, '').strip()
        if value:
            names.add(unicodedata.normalize('NFKC', value).casefold())
    try:
        home = PureWindowsPath(Path.home()).name.strip()
    except (OSError, RuntimeError, KeyError):
        home = ''
    if home:
        names.add(unicodedata.normalize('NFKC', home).casefold())
    return names


def library_label(folder):
    # Even the last component can be a user account, share or URL token.
    return 'Biblioteca selecionada' if folder else 'Nenhuma pasta escolhida'


def display_name(value, fallback='Documento'):
    """Accept a single plain name, never a path, query or account."""
    name = str(value or '').strip()
    if (not name or name in ('.', '..')
            or any(char in name for char in '/\\:?@<>|"*')
            or not name.isprintable()):
        return fallback
    normalized = unicodedata.normalize('NFKC', name).casefold()
    candidates = {normalized}
    if '.' in name:
        candidates.add(unicodedata.normalize('NFKC', name.rsplit('.', 1)[0]).strip().casefold())
    if candidates & _account_names():
        return fallback
    return name


def folder_name(folder):
    """Last folder component only; never a UNC prefix, URL or account."""
    raw = str(folder or '').strip()
    if (not raw or raw in ('.', '..', '~')
            or raw.startswith(('\\\\', '//'))
            or '://' in raw or '?' in raw or '#' in raw):
        return 'Pasta'
    path = PureWindowsPath(raw)
    parts = [part for part in path.parts if part not in (path.anchor, '\\', '/')]
    if not parts:
        return 'Pasta'
    if len(parts) > 1 and parts[-2].casefold() in ('users', 'home', 'usuários', 'usuarios'):
        return 'Pasta'
    return display_name(path.name, 'Pasta')


def safe_message(value, fallback='Operação não concluída.'):
    """Keep a curated error sentence, rejecting anything path/URL/account-like."""
    text = str(value or '').strip()
    if (not text or len(text) > 500
            or any(not char.isprintable() and char not in '\n\r\t' for char in text)
            or any(char in text for char in '/\\?#@')
            or re.search(r'(?:^|\s)[A-Za-z]:', text)):
        return fallback
    normalized = unicodedata.normalize('NFKC', text).casefold()
    for account in _account_names():
        if re.search(r'(?<!\w)' + re.escape(account) + r'(?!\w)', normalized):
            return fallback
    return text


class ElidedLabel(QLabel):
    """Let the layout shrink while retaining the safe text for a later resize."""

    def __init__(self, text='', parent=None):
        super().__init__(parent)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self._full_text = ''
        self.setText(text)

    def setText(self, text):
        text = '' if text is None else str(text)
        if self._full_text != text:
            self._full_text = text
            self.setAccessibleName(text)
            self._refresh()
            self.updateGeometry()

    def clear(self):
        super().clear()
        if self._full_text:
            self._full_text = ''
            self.setAccessibleName('')
            self.updateGeometry()

    def fullText(self):
        return getattr(self, '_full_text', '')

    def _refresh(self):
        full_text = getattr(self, '_full_text', '')
        text = self.fontMetrics().elidedText(
            full_text, Qt.TextElideMode.ElideRight, max(0, self.contentsRect().width()))
        if text != self.text():
            super().setText(text)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._refresh()
            self.updateGeometry()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh()

    def sizeHint(self):
        hint = super().sizeHint()
        width = self.fontMetrics().horizontalAdvance(getattr(self, '_full_text', '')) + 2
        return QSize(max(width, hint.width()), hint.height())

    def minimumSizeHint(self):
        return QSize(0, super().minimumSizeHint().height())
