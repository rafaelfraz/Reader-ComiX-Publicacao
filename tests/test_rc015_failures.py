"""Offline fault injection against real Qt controls, files and isolated SQLite."""
import logging
from pathlib import Path
import shutil
import sqlite3
import sys
from unittest.mock import Mock

import pytest
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QMessageBox

from reader_comix import legacy_app as app, runtime_log
from reader_comix.cloud.drive import DownloadCancelled
from reader_comix.formats import ocr
from reader_comix.ui import translation_panel as panel
from reader_comix.ui.cover_workers import ComicCoverTask, CoverResultSignal
from reader_comix.ui.drive_dialog import _DriveWorker
from tests.isolation import run_python

ROOT = Path(__file__).resolve().parents[1]
SECRET = r'C:\Users\ContaTeste\privado.pdf?token=CANARY015'


@pytest.fixture
def events(monkeypatch):
    records = []
    logger = logging.Logger('rc015')
    handler = logging.Handler()
    handler.emit = lambda record: records.append(record.getMessage())
    logger.addHandler(handler)
    monkeypatch.setattr(runtime_log, 'LOGGER', logger)
    warnings = []
    monkeypatch.setattr(QMessageBox, 'warning', lambda parent, title, text: warnings.append(text))
    yield records, warnings
    for value in records + warnings:
        assert not any(part in value for part in ('ContaTeste', 'CANARY015', 'privado.pdf'))


@pytest.fixture
def reader(qtbot, tmp_path, events):
    book = tmp_path / 'original.pdf'
    shutil.copyfile(ROOT / 'samples/PDF_misto_PR2_passo3B.pdf', book)
    window = app.Reader(tmp_path / 'books.sqlite3')
    qtbot.addWidget(window)
    window.show()
    QApplication.processEvents()
    assert window.open_book(str(book))
    window.move(1)
    yield window
    window.close()


@pytest.mark.parametrize('kind', ['missing', 'corrupt', 'cancel', 'storage', 'settings', 'network'])
def test_failed_open_preserves_session_and_progress(reader, events, monkeypatch, tmp_path, kind):
    records, warnings = events
    previous = reader.book, reader.index, reader.current_path, reader._active_token
    bad = tmp_path / 'bad.pdf'
    if kind != 'missing':
        bad.write_bytes(b'invalid PDF')
    remote = None
    code = 'CMX-OPEN-001'
    if kind == 'cancel':
        monkeypatch.setattr(app, 'open_document', Mock(side_effect=app.ReadingCancelled()))
    if kind == 'network':
        remote = Mock()
        remote.open_book.side_effect = TimeoutError(SECRET)
        code = 'CMX-NETWORK-001'
    if kind in ('storage', 'settings'):
        code = 'CMX-STORAGE-001'
        candidate = Mock(pages=range(2))
        monkeypatch.setattr(app, 'open_document', Mock(return_value=candidate))
        monkeypatch.setattr(reader.library, 'options' if kind == 'settings' else 'add', Mock(side_effect=sqlite3.OperationalError(SECRET)))
    assert reader.open_book(str(bad), remote_document=remote) is False
    assert previous == (reader.book, reader.index, reader.current_path, reader._active_token)
    assert reader.library.get(reader.current_path)['page'] == reader.index
    assert reader._sessions.runnable(reader._active_token)
    assert not reader._opening and QApplication.overrideCursor() is None
    if kind in ('storage', 'settings'):
        candidate.close.assert_called_once()
    if kind == 'cancel':
        assert not records and not warnings
    else:
        assert code in warnings[-1] and code in records[-1]


@pytest.mark.parametrize('kind', ['exception', 'empty', 'scale'])
def test_render_failure_is_non_modal_and_recoverable(reader, events, monkeypatch, kind):
    records, warnings = events
    with monkeypatch.context() as patch:
        if kind == 'scale':
            patch.setattr(reader, '_render_current', Mock(side_effect=RuntimeError(SECRET)))
        else:
            pix = Mock(return_value=QPixmap()) if kind == 'empty' else Mock(side_effect=ValueError(SECRET))
            patch.setattr(reader.book, 'pixmap', pix)
        reader.load_display()
        assert 'CMX-RENDER-001' in reader.statusBar().currentMessage()
        assert 'CMX-RENDER-001' in records[-1] and not warnings
    reader.load_display()
    assert not reader.page.pixmap().isNull()
    assert 'CMX-RENDER-001' not in reader.statusBar().currentMessage()


@pytest.mark.parametrize('cancel', [True, False])
def test_ocr_cleanup(reader, monkeypatch, events, cancel):
    records, warnings = events
    summaries = []
    monkeypatch.setattr(QMessageBox, 'exec', lambda box: summaries.append(box.text()))
    error = app.ReadingCancelled() if cancel else OSError(SECRET)
    process = Mock(side_effect=error)
    monkeypatch.setattr(ocr, 'run_ocr_process', process)
    reader.run_pdf_ocr(dict(pages=[0], dpi=72, contrast=False, rotation=0,
                            language='por', psm=3, executable='fake'))
    process.assert_called_once()
    assert not reader._ocr_running and not warnings and 'CANARY015' not in summaries[0]
    if cancel:
        assert 'interrompido' in summaries[0] and not records
    else:
        assert 'CMX-OCR-001' in records[-1] and 'CMX-OCR-001' in summaries[0]


def test_drive_cancel_has_distinct_signal(qapp, events):
    session = Mock()
    session.browser.download.side_effect = DownloadCancelled()
    worker = _DriveWorker('download', session)
    cancelled, failed = [], []
    worker.cancelled.connect(lambda: cancelled.append(True))
    worker.failed.connect(failed.append)
    worker.run()
    assert cancelled == [True] and not failed and not events[0]


def test_translation_error_and_cancel(reader, events, monkeypatch):
    records, warnings = events
    dock = panel.TranslationDock(reader)
    monkeypatch.setattr(panel.OllamaTranslator, 'installed_models', Mock(side_effect=TimeoutError(SECRET)))
    task = panel.TranslationTask('models', {})
    task.completed.connect(dock._job_completed)
    task.run()
    assert len(records) == 1 and 'CMX-NETWORK-001' in records[0]
    assert 'CMX-NETWORK-001' in dock.caption.text() and 'CMX-NETWORK-001' in warnings[0]
    dock._job_completed(None, panel.CANCELLED)
    assert len(records) == len(warnings) == 1 and dock.job is None
    assert dock.caption.text() == panel.CANCELLED


def test_cover_failure_has_no_raw_details(qapp, events, tmp_path):
    signal = CoverResultSignal()
    result = []
    signal.ready.connect(lambda *args: result.append(args))
    ComicCoverTask(1, str(tmp_path / 'CANARY015.cbz'), 'stamp', tmp_path, signal).run()
    assert 'CMX-RENDER-001' in result[0][-2] and 'CANARY015' not in result[0][-2]
    assert 'CMX-RENDER-001' in events[0][-1]


@pytest.mark.parametrize('command, code', [('--diagnose', 'CMX-STORAGE-001'),
                                          ('--verify-bundle', 'CMX-STARTUP-001')])
def test_cli_fails_closed_without_dialog_or_traceback(tmp_path, command, code):
    # Inject a failed verification even on machines with an installed bundle.
    script = """
import runpy, sys
from unittest.mock import Mock
from reader_comix import release_checks
release_checks.verify_bundle = Mock(side_effect=RuntimeError('CANARY015'))
sys.argv[0] = 'main.py'
runpy.run_path('main.py', run_name='__main__')
"""
    args = [sys.executable, '-O', '-c', script, command]
    if command == '--diagnose':
        target = tmp_path / 'CANARY015.zip'
        target.write_bytes(b'keep')
        args.append(str(target))
    result = run_python(args, profile=tmp_path, timeout=20, capture_output=True, text=True)
    assert result.returncode == 1 and code in result.stderr
    assert 'Traceback' not in result.stderr and 'CANARY015' not in result.stderr
    log = (tmp_path / 'localappdata/CMX/logs/reader.log').read_text('utf8')
    assert code in log and 'CANARY015' not in log
    if command == '--diagnose':
        assert target.read_bytes() == b'keep'


def test_remote_page_failure(reader, events, monkeypatch):
    from reader_comix.cloud.ranges import RangeError
    records, warnings = events
    monkeypatch.setattr(reader.book, 'pixmap', Mock(side_effect=RangeError(SECRET)))
    reader.load_display()
    assert 'CMX-NETWORK-001' in reader.statusBar().currentMessage()
    assert 'CMX-NETWORK-001' in records[-1] and not warnings


def test_disconnect_retry(monkeypatch):
    from reader_comix.cloud.drive import DriveSession, DriveError
    vault = Mock()
    monkeypatch.setitem(sys.modules, 'keyring', vault)
    session = DriveSession()
    session.browser = Mock()
    session._client_id = 'CANARY015'
    vault.delete_password.side_effect = OSError(SECRET)
    with pytest.raises(DriveError) as error:
        session.disconnect()
    assert 'CANARY015' not in str(error.value)
    assert session.browser is None and session._client_id == 'CANARY015'
    vault.delete_password.side_effect = None
    session.disconnect()
    assert session._client_id is None
