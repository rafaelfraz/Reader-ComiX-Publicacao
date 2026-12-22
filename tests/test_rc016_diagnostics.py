import json
import logging
import os
from pathlib import Path
import sys
from zipfile import ZipFile

import pytest

from reader_comix import runtime_log as log
from tests.isolation import run_python


@pytest.fixture
def folder(tmp_path, monkeypatch):
    logger = logging.Logger('rc016')
    monkeypatch.setattr(log, 'LOGGER', logger)
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    path = log.log_directory()
    path.mkdir(parents=True)
    yield path
    for handler in logger.handlers:
        handler.close()


def test_rotation_and_privacy(folder, monkeypatch):
    monkeypatch.setattr(log, 'MAX_LOG', 220)
    for _ in range(35):
        log.report_error('CMX-OPEN-001', type('CANARY', (Exception,), {})('CANARY'))
    log.report_error('CANARY', ValueError('CANARY'))
    log.LOGGER.warning('CANARY')
    assert len(log.LOGGER.handlers) == 1
    assert {p.name for p in folder.iterdir()} == set(log.NAMES)
    for p in folder.iterdir():
        assert p.stat().st_size <= 220 and b'CANARY' not in p.read_bytes()


def test_unavailable(folder):
    folder.rmdir()
    folder.write_text('blocked')
    log.configure_logging()
    log.report_error('CMX-OPEN-001', OSError())
    assert isinstance(log.LOGGER.handlers[0], logging.NullHandler)


def test_legacy(folder, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv('QT_QPA_PLATFORM', 'CANARY')
    monkeypatch.setenv('CMX_SESSION_BACKEND', 'CANARY')
    (folder / 'reader.log').write_bytes(
        b'CMX-OPEN-001 exception=ValueError\nCMX-OPEN-001 exception=CANARY\n'
        b'Bearer CANARY\nC:/Users/CANARY\nTraceback CANARY\xff\n')
    (folder / 'reader.log.1').write_bytes(b'x' * (log.MAX_LOG + 1))
    (folder / 'notes').write_text('CANARY')
    output = tmp_path / 'safe.zip'
    with ZipFile(log.export_diagnostics(output)) as z:
        assert z.testzip() is None
        assert set(z.namelist()) == {'environment.json', 'reader.log'}
        assert z.read('reader.log') == b'CMX-OPEN-001 exception=ValueError\n'
        assert b'CANARY' not in z.read('environment.json')
        assert json.loads(z.read('environment.json'))['omitted']
    assert 'omitidos' in capsys.readouterr().err
    before = output.read_bytes()
    with pytest.raises(FileExistsError):
        log.export_diagnostics(output)
    assert output.read_bytes() == before


@pytest.mark.parametrize('link', ['hard', 'symbolic'])
def test_link(folder, tmp_path, link):
    target = tmp_path / 'private'
    target.write_text('CMX-OPEN-001 exception=ValueError\n')
    before = target.read_bytes()
    try:
        (os.link if link == 'hard' else os.symlink)(target, folder / 'reader.log')
    except OSError:
        pytest.skip('Link unavailable')
    log.configure_logging()
    assert target.read_bytes() == before
    with ZipFile(log.export_diagnostics(tmp_path / 'out.zip')) as z:
        assert z.namelist() == ['environment.json']
        assert json.loads(z.read('environment.json'))['omitted']


def test_limits_and_write_failure(folder, tmp_path, monkeypatch):
    output = tmp_path / 'out.zip'
    with monkeypatch.context() as patch:
        patch.setattr(log, 'MAX_ZIP', 20)
        with pytest.raises(OSError):
            log.export_diagnostics(output)
        assert not output.exists()
    original = Path.open

    class Broken:
        def __enter__(self):
            self.stream = original(output, 'xb')
            return self

        def write(self, data):
            self.stream.write(data[:8])
            raise OSError('full')

        def __exit__(self, *args):
            self.stream.close()

    monkeypatch.setattr(Path, 'open', lambda *args: Broken())
    with pytest.raises(OSError):
        log.export_diagnostics(output)
    assert not output.exists()


def test_no_gui(tmp_path):
    script = """
import runpy, sys
try:
    runpy.run_path('main.py', run_name='__main__')
except SystemExit as e:
    assert e.code == 0
assert 'PySide6' not in sys.modules
assert 'reader_comix.cloud.drive' not in sys.modules
"""
    output = tmp_path / 'CANARY.zip'
    result = run_python([sys.executable, '-c', script, '--diagnose', str(output)],
                        profile=tmp_path, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    assert output.exists() and result.stdout.splitlines() == [str(output)]
    assert 'CANARY' not in result.stderr
    with ZipFile(output) as archive:
        assert all(b'CANARY' not in archive.read(name) for name in archive.namelist())
