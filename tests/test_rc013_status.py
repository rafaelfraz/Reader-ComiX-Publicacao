"""RC-013: status/labels never expose full paths, account names or URLs.

Synthetic fixtures only: temporary profile/SQLite, copied sample documents and
Windows/Unicode/UNC/URL strings. No real library, network or user service.
"""
from pathlib import Path
import re
import shutil
import sqlite3
import types

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from reader_comix.__version__ import __version__
from reader_comix.error_codes import message_with_code
from reader_comix.legacy_app import Reader
from reader_comix.ui import status
from reader_comix.ui.status import (
    ElidedLabel, display_name, folder_name, library_label, safe_message,
)

ROOT = Path(__file__).resolve().parents[1]
ACCOUNT = 'ContaTeste'
RAW_WINDOWS_ERROR = (
    "[Errno 13] Permission denied: "
    r"'C:\Users\ContaTeste\Documentos\segredo.pdf' ?token=abc"
)


@pytest.fixture
def account(monkeypatch):
    """Deterministic synthetic account without reading the real user profile."""
    monkeypatch.setattr(status, '_account_names', lambda: {'contateste'})
    return ACCOUNT


# --- RC-013 pure status/label helpers -------------------------------------

def test_folder_name_never_returns_full_path_or_account(account):
    assert folder_name(r'C:\Users\ContaTeste\Documentos\Quadrinhos') == 'Quadrinhos'
    assert folder_name(r'C:\Biblioteca\Ação & Aventura') == 'Ação & Aventura'
    assert folder_name(r'C:\Biblioteca\Mangás 日本語') == 'Mangás 日本語'
    assert folder_name(r'C:\Users\ContaTeste') == 'Pasta'
    assert folder_name(r'C:\Users\ContaTeste\Livros') == 'Livros'
    assert folder_name(r'\\servidor\compartilhado\Livros') == 'Pasta'
    assert folder_name('//servidor/compartilhado/Livros') == 'Pasta'
    assert folder_name('https://drive.google.com/drive/folders/abc?usp=sharing') == 'Pasta'
    assert folder_name(r'C:\Biblioteca\Livros?download=1') == 'Pasta'
    assert folder_name(r'C:\Biblioteca\Livros#secao') == 'Pasta'
    assert folder_name('C:\\') == 'Pasta'
    assert folder_name('D:/') == 'Pasta'
    assert folder_name('/home/contateste') == 'Pasta'
    assert folder_name('~') == 'Pasta'
    assert folder_name('.') == 'Pasta'
    assert folder_name('..') == 'Pasta'
    assert folder_name('') == 'Pasta'
    assert folder_name(None) == 'Pasta'


def test_folder_name_limits_long_names_to_last_component(account):
    name = 'Pasta_' + 'x' * 300
    result = folder_name(r'C:\Users\ContaTeste\Documentos' + '\\' + name)
    assert result == name
    assert r'C:\Users' not in result and 'ContaTeste' not in result


def test_library_label_is_always_generic(account):
    assert library_label(r'C:\Users\ContaTeste\Livros') == 'Biblioteca selecionada'
    assert library_label(r'\\servidor\share\Livros') == 'Biblioteca selecionada'
    assert library_label('') == 'Nenhuma pasta escolhida'
    assert library_label(None) == 'Nenhuma pasta escolhida'
    for folder in (r'C:\Users\ContaTeste\Livros', 'https://host/x?y=1'):
        label = library_label(folder)
        assert ACCOUNT not in label and '\\' not in label and '/' not in label


def test_display_name_accepts_plain_unicode_and_rejects_paths_accounts(account):
    assert display_name('Ação & Aventura') == 'Ação & Aventura'
    assert display_name('  Mangás 日本語  ') == 'Mangás 日本語'
    assert display_name('Livro 01 - Edição especial') == 'Livro 01 - Edição especial'
    assert display_name('Livro.pdf') == 'Livro.pdf'
    assert display_name('', 'Documento') == 'Documento'

    for value in (
        r'C:\Users\ContaTeste\Livro.pdf',
        r'\\servidor\share\Livro.pdf',
        '/home/pessoa/livro.pdf',
        'https://drive.google.com/file/d/abc/view?usp=sharing',
        'Livro.pdf?token=abc',
        'ContaTeste',
        'contateste',
        'ContaTeste.pdf',
        'ＣｏｎｔａＴｅｓｔｅ',  # NFKC full-width account name
        'C:documento',
        'joao@example.com',
        'Pasta|nome',
        'Nome"com"aspas',
        'a<b>c',
        'nome*invalido',
        '.',
        '..',
        'nome\nquebrado',
        'nome\tquebrado',
        '',
        None,
    ):
        assert display_name(value, 'Documento') == 'Documento', repr(value)

    assert display_name('C:\\x', 'Pasta') == 'Pasta'
    assert display_name('ContaTeste', 'Pasta') == 'Pasta'


def test_safe_message_keeps_curated_text_and_rejects_leaks(account):
    curated = 'Não foi possível abrir este arquivo. Confira se está completo.'
    assert safe_message(curated, 'fallback') == curated
    multiline = 'Falha ao ler página 3.\nTente novamente.'
    assert safe_message(multiline, 'fallback') == multiline
    assert safe_message('  Texto seguro.  ', 'fallback') == 'Texto seguro.'

    for value in (
        RAW_WINDOWS_ERROR,
        r'PermissionError: C:\Users\ContaTeste\segredo.pdf',
        '/home/pessoa/segredo.pdf',
        'https://exemplo.invalid/api?token=segredo',
        'Arquivo?download=1',
        'ContaTeste não autorizado',
        'falha da conta contateste',
        'falha da conta ＣｏｎｔａＴｅｓｔｅ',
        'Disco D: cheio',
        'C:falhou',
        'mensagem\x00oculta',
        'x' * 501,
        '',
        None,
    ):
        assert safe_message(value, 'fallback') == 'fallback', repr(value)
    assert safe_message(ValueError(RAW_WINDOWS_ERROR), 'fallback') == 'fallback'


def test_account_names_from_environment_and_home_are_normalized(monkeypatch):
    monkeypatch.setenv('USERNAME', 'UsuárioTeste')
    monkeypatch.setenv('USER', '')
    monkeypatch.setenv('LOGNAME', 'NoutraConta')
    fake_path = types.SimpleNamespace(home=lambda: Path(r'C:\Users\ContaCasa'))
    monkeypatch.setattr(status, 'Path', fake_path)

    names = status._account_names()
    assert names == {'usuárioteste', 'noutraconta', 'contacasa'}

    # NFKC + casefold rejects decomposed/uppercase/full-width variants.
    assert display_name('UsuárioTeste', 'Documento') == 'Documento'
    assert display_name('USUA\u0301RIOTESTE', 'Documento') == 'Documento'
    assert display_name('Usua\u0301rioTeste.pdf', 'Documento') == 'Documento'
    assert display_name('ＮＯＵＴＲＡＣＯＮＴＡ', 'Documento') == 'Documento'
    assert display_name('ContaCasa', 'Documento') == 'Documento'
    assert display_name(r'C:\Dados\ContaCasa', 'Documento') == 'Documento'
    assert folder_name(r'C:\Dados\ContaCasa') == 'Pasta'
    assert safe_message('Falha para UsuárioTeste', 'fallback') == 'fallback'
    assert safe_message('Falha para noutraconta!', 'fallback') == 'fallback'
    # Unrelated names containing the account token are not a false positive
    # for display names, but standalone words are rejected by safe_message.
    assert display_name('UsuárioTesteDois', 'Documento') == 'UsuárioTesteDois'


# --- ElidedLabel behavior --------------------------------------------------

def test_elided_label_elides_plain_text_without_losing_full_text(qtbot):
    full = ('Coleção sintética de nomes muito longos — Ação & Aventura 日本語 ' * 3).strip()
    label = ElidedLabel(full)
    qtbot.addWidget(label)
    label.resize(160, 30)
    label.show()
    QApplication.processEvents()

    assert label.textFormat() == Qt.TextFormat.PlainText
    assert label.fullText() == full
    assert label.accessibleName() == full
    assert label.text() != full and len(label.text()) < len(full)
    assert label.text().endswith('…')
    assert label.sizeHint().width() > label.width()
    assert label.minimumSizeHint().width() == 0

    # No rich text interpretation, even for HTML-like synthetic names.
    html = '<b>Ação</b> & <i>aventura</i> ' + 'x' * 80
    label.resize(500, 30)
    label.setText(html)
    QApplication.processEvents()
    assert label.textFormat() == Qt.TextFormat.PlainText
    assert label.fullText() == html and label.accessibleName() == html
    assert label.text().startswith('<b>')

    # Wider resize restores the complete text; narrower resize elides again.
    label.setText(full)
    label.resize(label.sizeHint().width() + 20, 30)
    QApplication.processEvents()
    assert label.text() == full
    label.resize(160, 30)
    QApplication.processEvents()
    assert label.text() != full and label.text().endswith('…')

    # Font changes refresh the elided text against the same full text.
    narrow_text = label.text()
    label.setFont(QFont('Arial', 26))
    QApplication.processEvents()
    expected = label.fontMetrics().elidedText(
        full, Qt.TextElideMode.ElideRight, max(0, label.contentsRect().width()))
    assert label.text() == expected
    assert len(label.text()) < len(narrow_text)
    assert label.fullText() == full and label.accessibleName() == full

    # Style changes and resize refresh to a consistent elided representation.
    label.setStyleSheet('font-size: 11px;')
    QApplication.processEvents()
    expected = label.fontMetrics().elidedText(
        full, Qt.TextElideMode.ElideRight, max(0, label.contentsRect().width()))
    assert label.text() == expected

    label.clear()
    QApplication.processEvents()
    assert label.text() == ''
    assert label.fullText() == ''
    assert label.accessibleName() == ''

    label.setText(None)
    assert label.text() == '' and label.fullText() == '' and label.accessibleName() == ''


# --- Real Qt library home in an isolated temporary profile ----------------

def _row_for(model, path):
    for row in range(model.rowCount()):
        index = model.index(row)
        if index.data(Qt.ItemDataRole.UserRole) == str(path):
            return row, index
    raise AssertionError(f'row not found: {path}')


@pytest.fixture
def reader_factory(qtbot, tmp_path, monkeypatch):
    readers = []

    def make(name='library.sqlite3'):
        reader = Reader(tmp_path / name)
        qtbot.addWidget(reader)
        readers.append(reader)
        reader.resize(1100, 800)
        reader.show()
        QApplication.processEvents()
        return reader

    yield make
    for reader in readers:
        if not reader.closed:
            reader.close()


def test_library_home_generic_labels_safe_roles_and_elision(
        qtbot, tmp_path, monkeypatch, account, reader_factory):
    # Avoid background cover parsing/generation in this status/label test.
    from reader_comix.ui.home import LibraryHome
    monkeypatch.setattr(LibraryHome, 'load_cover', lambda self: None)

    reader = reader_factory('home.sqlite3')
    home = reader.home
    assert home.folder == ''
    assert home.folder_label.fullText() == 'Nenhuma pasta escolhida'
    assert home.location_label.fullText() == 'Selecione a biblioteca principal'
    assert home.folder_label.accessibleName() == 'Nenhuma pasta escolhida'
    assert isinstance(home.folder_label, ElidedLabel)
    assert isinstance(home.location_label, ElidedLabel)
    assert isinstance(home.title, ElidedLabel)

    root = (tmp_path / 'Estante').resolve()
    adventure = root / 'Ação & Aventura'
    users = root / 'Users'
    account_folder = users / ACCOUNT
    account_folder.mkdir(parents=True)
    adventure.mkdir()
    long_stem = 'Livro_com_nome_muito_longo_sintetico_para_elisar_a_estante_日本語'
    book_adventure = root / 'Ação & Aventura.pdf'
    book_account = root / f'{ACCOUNT}.pdf'
    book_long = root / f'{long_stem}.cbz'
    for book in (book_adventure, book_account, book_long):
        book.write_bytes(b'fixture')

    home.set_folder(str(root))
    qtbot.waitUntil(lambda: home._scan_future is None, timeout=10000)
    home.loader.stop()
    QApplication.processEvents()

    assert home.folder_label.fullText() == 'Biblioteca selecionada'
    assert home.folder_label.accessibleName() == 'Biblioteca selecionada'
    assert str(root) not in home.folder_label.fullText()
    assert ACCOUNT not in home.folder_label.fullText()
    assert home.location_label.fullText() == 'Biblioteca'
    assert home.location_label.accessibleName() == 'Biblioteca'

    model = home.shelf
    # Folder: safe breadcrumb, display/tooltip, raw path kept for opening.
    folder_row, _ = _row_for(model, adventure)
    assert model.index(folder_row).data(Qt.ItemDataRole.DisplayRole) == 'Ação & Aventura'
    assert model.index(folder_row).data(Qt.ItemDataRole.ToolTipRole) == 'Pasta: Ação & Aventura'
    assert model.index(folder_row).data(Qt.ItemDataRole.UserRole) == str(adventure)
    assert model.index(folder_row).data(home.ROLE_KIND) == 'folder'

    # Book with a plain Unicode name: display name safe, raw path for opening.
    adv_row, _ = _row_for(model, home.reader.library.key(book_adventure))
    adv_display = model.index(adv_row).data(Qt.ItemDataRole.DisplayRole)
    assert adv_display.casefold() == 'ação & aventura'
    assert model.index(adv_row).data(Qt.ItemDataRole.ToolTipRole) == Path(
        home.reader.library.key(book_adventure)).name
    assert model.index(adv_row).data(Qt.ItemDataRole.UserRole) == home.reader.library.key(book_adventure)

    # Account-like filename stem and filename are never shown.
    acc_row, _ = _row_for(model, home.reader.library.key(book_account))
    assert model.index(acc_row).data(Qt.ItemDataRole.DisplayRole) == 'Documento'
    assert model.index(acc_row).data(Qt.ItemDataRole.ToolTipRole) == 'Documento'
    assert model.index(acc_row).data(Qt.ItemDataRole.UserRole) == home.reader.library.key(book_account)

    # Cover error text is sanitized before persisting/displaying.
    bad_cover_path = home.reader.library.key(book_account)
    home._persist_cover(bad_cover_path, 'synthetic-stamp', '', RAW_WINDOWS_ERROR, 0)
    assert home._covers[bad_cover_path]['error'] == 'Não foi possível gerar a capa.'
    row = home.reader.library.db.execute(
        'SELECT error FROM cover_cache WHERE path=?', (bad_cover_path,)).fetchone()
    assert row['error'] == 'Não foi possível gerar a capa.'
    assert model.index(acc_row).data(Qt.ItemDataRole.ToolTipRole) == (
        'Documento\nCapa indisponível.')

    # Long synthetic title: full text accessible, display elided in the rail.
    long_row, _ = _row_for(model, home.reader.library.key(book_long))
    long_display = model.index(long_row).data(Qt.ItemDataRole.DisplayRole)
    long_tooltip = model.index(long_row).data(Qt.ItemDataRole.ToolTipRole)
    assert long_display.casefold() == long_stem.replace('_', ' ').casefold()
    assert '…' not in long_display
    assert long_tooltip == Path(home.reader.library.key(book_long)).name
    home.grid.setCurrentIndex(model.index(long_row))
    QApplication.processEvents()
    qtbot.waitUntil(lambda: home.title.width() > 0, timeout=2000)
    assert home.title.fullText() == long_display
    assert home.title.accessibleName() == long_display
    assert home.title.text() != long_display and home.title.text().endswith('…')
    assert home.title.toolTip() == long_tooltip
    assert home.open_button.isEnabled() and home.move_button.isEnabled()

    # Every visible Display/ToolTip role is free of folders, drive/UNC/URL.
    for row in range(model.rowCount()):
        index = model.index(row)
        for role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            value = index.data(role)
            if not value:
                continue
            text = str(value)
            assert str(root) not in text, (row, role, text)
            assert ACCOUNT not in text, (row, role, text)
            assert '\\' not in text and '/' not in text, (row, role, text)
            # No drive letter, URL scheme or UNC prefix (plain "Pasta: " ok).
            assert re.search(r'(?:^|\s)[A-Za-z]:', text) is None, (row, role, text)

    # Navigating into subfolders keeps raw path roles for open/rename actions
    # but breadcrumb/folder labels hide account-identifying components.
    home.open_folder(str(adventure))
    QApplication.processEvents()
    assert home.location_label.fullText() == 'Biblioteca / Ação & Aventura'
    assert home.location_label.accessibleName() == 'Biblioteca / Ação & Aventura'
    assert 'C:\\' not in home.location_label.fullText()
    home.go_up()
    QApplication.processEvents()
    assert home.location_label.fullText() == 'Biblioteca'
    home.open_folder(str(users))
    QApplication.processEvents()
    assert home.location_label.fullText() == 'Biblioteca / Users'
    child_row, _ = _row_for(model, account_folder)
    assert model.index(child_row).data(Qt.ItemDataRole.DisplayRole) == 'Pasta'
    assert model.index(child_row).data(Qt.ItemDataRole.ToolTipRole) == 'Pasta: Pasta'
    assert model.index(child_row).data(Qt.ItemDataRole.UserRole) == str(account_folder)
    home.open_folder(str(account_folder))
    QApplication.processEvents()
    assert home.location_label.fullText() == 'Biblioteca / Pasta'
    assert ACCOUNT not in home.location_label.fullText()
    assert ACCOUNT not in home.location_label.accessibleName()

    # Existing locate/open actions and menu entries remain available.
    assert callable(reader.choose_file) and callable(reader.open_book)
    assert callable(reader.export_page) and callable(reader.home.move_selected)
    menu_texts = {action.text() for action in reader.findChildren(type(reader.export_action))}
    assert 'Abrir arquivo' in menu_texts
    assert 'Abrir arquivo…' in menu_texts
    assert 'Salvar página como JPEG…' in menu_texts


# --- Real Qt reader status, indicators, export and dialogs ----------------

def _warning_patch(monkeypatch):
    calls = []

    def warning(parent, title, text, *args, **kwargs):
        calls.append((title, text))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, 'warning', staticmethod(warning))
    return calls


def test_reader_indicators_private_title_export_and_storage(
        qtbot, tmp_path, monkeypatch, account, reader_factory):
    reader = reader_factory('reader.sqlite3')
    sample = tmp_path / 'Biblioteca' / ACCOUNT / f'{ACCOUNT}.pdf'
    sample.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / 'samples' / 'PDF_misto_PR2_passo3B.pdf', sample)
    warnings = _warning_patch(monkeypatch)

    assert reader.open_book(str(sample))
    qtbot.wait(50)
    assert reader.book is not None
    total = len(reader.book.pages)
    assert total > 1
    title = reader.windowTitle()
    assert title == f'Reader Comix {__version__} — Documento'
    assert ACCOUNT not in title and str(tmp_path) not in title
    assert '\\' not in title and '/' not in title

    # Explicit unsafe display_name is not persisted and does not leak.
    assert reader.open_book(str(sample), display_name=RAW_WINDOWS_ERROR)
    qtbot.wait(30)
    assert reader.windowTitle() == f'Reader Comix {__version__} — Documento'
    stored = reader.library.get(str(sample))
    assert stored['title'] == ACCOUNT
    assert '\\' not in stored['title'] and '?' not in stored['title']

    # RC-012-compatible indicators: page, zoom and fit mode.
    reader.fit_page()
    qtbot.wait(80)
    assert reader.view_mode() == 'page'
    text = reader.counter.text()
    assert text.startswith(f'Página {reader.index + 1} de {total}')
    assert f'Zoom: {reader.scale:.0%}' in text
    assert reader.page_position.text() == f'Página {reader.index + 1} / {total}'
    assert reader.fitted.isEnabled() and not reader.width_action.isChecked()
    assert reader.export_action.isEnabled()

    reader.fit_width()
    qtbot.wait(80)
    assert reader.view_mode() == 'width'
    assert reader.width_action.isChecked()
    assert f'Zoom: {reader.scale:.0%}' in reader.counter.text()

    reader.set_zoom(1.25)
    qtbot.wait(30)
    assert reader.view_mode() == 'manual'
    assert reader.zoom_presets[125].isChecked()
    assert not reader.width_action.isChecked()
    assert 'Zoom: 125%' in reader.counter.text()

    reader.actual_size()
    qtbot.wait(30)
    assert reader.view_mode() == 'manual'
    assert reader.zoom_presets[100].isChecked()
    assert 'Zoom: 100%' in reader.counter.text()

    reader.fit_page()
    reader.navigate(1)
    qtbot.wait(80)
    assert reader.index == 1
    assert reader.counter.text().startswith(f'Página 2 de {total}')
    assert f'Zoom: {reader.scale:.0%}' in reader.counter.text()
    assert reader.page_position.text() == f'Página 2 / {total}'

    # Export: sanitized suggested name, real save function kept, safe status.
    export_dir = tmp_path / 'Exportacao'
    export_dir.mkdir()
    suggestions, questions = [], []

    def ask_save(parent, caption, suggested, filters):
        suggestions.append(suggested)
        return str(export_dir / f'{ACCOUNT}.jpg'), 'JPEG (*.jpg)'

    monkeypatch.setattr(QFileDialog, 'getSaveFileName', staticmethod(ask_save))
    reader.export_page()
    assert suggestions == [f'documento_pagina_{reader.index + 1:04d}.jpg']
    dest = export_dir / f'{ACCOUNT}.jpg'
    assert dest.is_file() and dest.stat().st_size > 0
    message = reader.statusBar().currentMessage()
    assert message == f'Página {reader.index + 1} salva em imagem'
    assert ACCOUNT not in message and str(tmp_path) not in message

    # Overwrite confirmation keeps the destination usable but shows no path.
    dest.write_bytes(b'old')
    monkeypatch.setattr(
        QFileDialog, 'getSaveFileName',
        staticmethod(lambda *a: (str(export_dir / ACCOUNT), 'JPEG (*.jpg)')))
    monkeypatch.setattr(
        QMessageBox, 'question',
        staticmethod(lambda parent, title, text, *a, **k: (
            questions.append((title, text)) or QMessageBox.StandardButton.No)))
    reader.export_page()
    assert dest.read_bytes() == b'old'
    assert questions == [(
        'Substituir imagem?',
        'O arquivo já existe:\nimagem\nDeseja substituí-lo?')]

    monkeypatch.setattr(
        QMessageBox, 'question',
        staticmethod(lambda parent, title, text, *a, **k: QMessageBox.StandardButton.Yes))
    reader.export_page()
    assert dest.stat().st_size > 3
    assert reader.statusBar().currentMessage() == (
        f'Página {reader.index + 1} salva em imagem')

    # A failing export reports a generic error, never the raw path/account.
    def broken_save(index, path):
        raise OSError(RAW_WINDOWS_ERROR)

    monkeypatch.setattr(reader, 'save_jpeg', broken_save)
    warnings.clear()
    monkeypatch.setattr(
        QFileDialog, 'getSaveFileName',
        staticmethod(lambda *a: (str(export_dir / 'Falha.jpg'), 'JPEG (*.jpg)')))
    reader.export_page()
    assert warnings == [(
        'Erro ao exportar',
        message_with_code('CMX-STORAGE-001'))]

    # storage_write keeps signature/once-per-failure semantics and sanitizes.
    def failing_storage():
        raise sqlite3.OperationalError(
            r"unable to open database file: C:\Users\ContaTeste\library.sqlite3")

    warnings.clear()
    assert reader.storage_write(failing_storage) is False
    assert warnings == [(
        'Falha ao salvar',
        message_with_code('CMX-STORAGE-001'))]
    assert reader.storage_warning is True
    warnings.clear()
    assert reader.storage_write(failing_storage) is False
    assert warnings == []
    assert reader.storage_write(lambda: None) is True
    assert reader.storage_warning is False

    # Library sidebar titles/tooltips are sanitized while pagination stays.
    hidden = tmp_path / 'Outro Livro.pdf'
    reader.library.add(hidden, 12)
    with reader.library.db:
        reader.library.db.execute(
            'UPDATE books SET title=?, collection=? WHERE path=?',
            (r'C:\Users\ContaTeste\ContaTeste.pdf', 'Geral',
             reader.library.key(hidden)))
    reader.refresh_library()
    entries = [(reader.titles.item(i).text(), reader.titles.item(i).toolTip())
               for i in range(reader.titles.count())]
    matching = [(text, tip) for text, tip in entries if 'Página 1 de 12' in text]
    assert matching
    text, tip = matching[0]
    assert text == 'Documento\nGeral · Página 1 de 12'
    assert tip == 'Documento\nGeral · Página 1 de 12'
    for value in (text, tip):
        assert ACCOUNT not in value and 'C:\\' not in value and '?' not in value

    # Translation warning/caption uses the same safe policy.
    from reader_comix.ui.translation_panel import TranslationDock
    dock = TranslationDock(reader)
    warnings.clear()
    dock._job_completed(None, RAW_WINDOWS_ERROR)
    assert dock.caption.text() == (
        'Falha: ' + message_with_code('CMX-NETWORK-001'))
    assert warnings == [(
        'Tradução/Reconhecimento',
        message_with_code('CMX-NETWORK-001'))]
    dock.deleteLater()
    QApplication.processEvents()


def test_reader_error_surfaces_sanitize_and_preserve_cleanup(
        qtbot, tmp_path, monkeypatch, account, reader_factory):
    import reader_comix.legacy_app as legacy_app

    reader = reader_factory('reader-errors.sqlite3')
    warnings = _warning_patch(monkeypatch)
    real_open = legacy_app.open_document

    # Opening failure: generic warning, no raw exception and no stale state.
    bad = tmp_path / 'Livro.pdf'
    bad.write_bytes(b'not a PDF')
    def broken_open(*args, **kwargs):
        raise RuntimeError(RAW_WINDOWS_ERROR)
    monkeypatch.setattr(legacy_app, 'open_document', broken_open)
    warnings.clear()
    assert reader.open_book(str(bad)) is False
    assert warnings == [(
        'Não foi possível abrir',
        message_with_code('CMX-OPEN-001'))]
    assert reader.book is None and reader.current_path is None
    assert reader.windowTitle() == f'Reader Comix {__version__} — Biblioteca'
    monkeypatch.setattr(legacy_app, 'open_document', real_open)

    # Open a valid synthetic copy with a plain safe name.
    sample = tmp_path / 'Biblioteca' / 'Livro de Teste.pdf'
    sample.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / 'samples' / 'PDF_misto_PR2_passo3B.pdf', sample)
    warnings.clear()
    assert reader.open_book(str(sample))
    qtbot.wait(40)
    assert reader.windowTitle() == f'Reader Comix {__version__} — Livro de Teste.pdf'
    assert warnings == []

    # Page rendering failure: status shows a generic page line, no path/query.
    original_transform = reader.transform_page
    def broken_transform(pixmap, index):
        raise RuntimeError(RAW_WINDOWS_ERROR)
    monkeypatch.setattr(reader, 'transform_page', broken_transform)
    reader.load_display()
    message = reader.statusBar().currentMessage()
    assert message.startswith(f'Página {reader.index + 1}: ')
    assert message_with_code('CMX-RENDER-001') in message
    assert ACCOUNT not in message and '\\' not in message and '?' not in message
    assert not reader.page.pixmap().isNull()
    monkeypatch.setattr(reader, 'transform_page', original_transform)
    reader.load_display()
    assert not reader.page.pixmap().isNull()
    assert f'Zoom: {reader.scale:.0%}' in reader.counter.text()

    # Lazy PDF loading failure: return home cleanly with a generic warning.
    warnings.clear()
    reader._pdf_loading_failed(reader.book, RuntimeError(RAW_WINDOWS_ERROR))
    assert reader.book is None and reader.current_path is None
    assert reader.screens.currentWidget() is reader.home
    assert reader.windowTitle() == f'Reader Comix {__version__} — Biblioteca'
    assert warnings == [(
        'PDF adaptável',
        message_with_code('CMX-OPEN-001'))]


# --- Worker error boundaries (no network, no user account) ----------------

def test_translation_worker_emits_safe_errors(qapp, monkeypatch):
    from reader_comix.ui import translation_panel

    class FailingTranslator:
        def __init__(self, *args, **kwargs):
            pass

        def installed_models(self):
            raise RuntimeError(RAW_WINDOWS_ERROR)

        def translate(self, **kwargs):
            raise RuntimeError(RAW_WINDOWS_ERROR)

    monkeypatch.setattr(translation_panel, 'OllamaTranslator', FailingTranslator)
    for kind in ('models', 'translate'):
        task = translation_panel.TranslationTask(kind, {})
        got = []
        task.completed.connect(lambda result, error: got.append((result, error)))
        task.run()
        assert got == [(None, message_with_code('CMX-NETWORK-001'))], kind

    class CuratedTranslator(FailingTranslator):
        def installed_models(self):
            raise ValueError('O Ollama local não está disponível.')

    monkeypatch.setattr(translation_panel, 'OllamaTranslator', CuratedTranslator)
    task = translation_panel.TranslationTask('models', {})
    got = []
    task.completed.connect(lambda result, error: got.append((result, error)))
    task.run()
    assert got == [(None, message_with_code('CMX-NETWORK-001'))]


def test_drive_worker_emits_sanitized_errors(qapp):
    from reader_comix.cloud.drive import DriveError
    from reader_comix.ui.drive_dialog import _DriveWorker

    class BrokenSession:
        browser = object()

        def connect(self, oauth_path):
            raise DriveError(RAW_WINDOWS_ERROR)

    worker = _DriveWorker('connect', BrokenSession())
    got = []
    worker.failed.connect(got.append)
    worker.run()
    assert got == [message_with_code('CMX-NETWORK-001')]

    class UnexpectedSession:
        browser = None

        def connect(self, oauth_path):
            raise RuntimeError(RAW_WINDOWS_ERROR)

    worker = _DriveWorker('connect', UnexpectedSession())
    got = []
    worker.failed.connect(got.append)
    worker.run()
    assert got == [
        message_with_code('CMX-NETWORK-001')]

    class CuratedSession:
        browser = None

    worker = _DriveWorker('list', CuratedSession())
    got = []
    worker.failed.connect(got.append)
    worker.run()
    assert got == [message_with_code('CMX-NETWORK-001')]
