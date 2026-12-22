"""Exercise the shipped selftest without a user's books, account or profile."""
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock

import pytest

from reader_comix import selftest as st
from tests.isolation import run_python


def invoke(tmp_path, *args, backend='python'):
    return run_python([sys.executable, '-O', str(st.ROOT / 'main.py'), *args],
                      profile=tmp_path, timeout=110, capture_output=True, text=True,
                      env=dict(os.environ, CMX_SESSION_BACKEND=backend, QT_QPA_PLATFORM='invalid'))


@pytest.mark.parametrize('args', [('--selftest',), ('--selftest', '--headless'),
                                  ('--headless', '--selftest')])
def test_offline(tmp_path, args):
    result = invoke(tmp_path, *args)
    assert result.returncode == 0, result.stdout + result.stderr
    rows = [json.loads(line) for line in result.stdout.splitlines()]
    assert [row['check'] for row in rows] == list(st.CHECKS)
    for row in rows:
        assert row['backend'] == row['requested'] == 'python'
        assert row['ms'] >= 0 and row['version'] == st.__version__
        if row['status'] == 'skip':
            assert row['check'] == 'ocr' and row['code'] == 'CMX-SELFTEST-OCR_UNAVAILABLE'
            assert not st.shutil.which('tesseract')
        else:
            assert row['status'] == 'pass'
    assert str(tmp_path) not in result.stdout
    assert not list(tmp_path.rglob('cmx-test-*'))
    assert not list(tmp_path.rglob('*.sqlite3'))


@pytest.mark.parametrize('flag', ['--version', '--selftest', '--verify-bundle', '--diagnose'])
def test_exclusive(tmp_path, flag):
    result = invoke(tmp_path, '--selftest', flag)
    assert result.returncode == 2 and not result.stdout


def test_bad_backend(tmp_path):
    result = invoke(tmp_path, '--selftest', backend='CANARY')
    assert result.returncode == 1 and 'CMX-SELFTEST-BACKEND' in result.stdout
    assert 'CANARY' not in result.stdout + result.stderr


def test_rust_no_fallback(monkeypatch, tmp_path):
    monkeypatch.setenv('CMX_SESSION_BACKEND', 'rust')
    monkeypatch.setitem(sys.modules, '_cmx_sessions', None)
    with pytest.raises(RuntimeError):
        st.worker('session', tmp_path)


def test_timeout_cleanup(monkeypatch, capsys):
    paths = []

    def timeout(kind, folder, backend, limit):
        paths.append(folder)
        (folder / 'canary').write_bytes(b'temp')
        raise subprocess.TimeoutExpired('CANARY', limit)
    monkeypatch.setattr(st, 'probe', timeout)
    assert st.run_selftest() == 1
    assert paths and all(not path.exists() for path in paths)
    output = capsys.readouterr().out
    assert 'CMX-SELFTEST-TIMEOUT' in output and 'CANARY' not in output


def test_total_limit(monkeypatch):
    monkeypatch.setattr(st, 'TOTAL_SECONDS', 0)
    probe = Mock()
    monkeypatch.setattr(st, 'probe', probe)
    assert st.run_selftest() == 1
    probe.assert_not_called()


def test_missing_ocr_dev(monkeypatch, tmp_path):
    monkeypatch.setattr(st, 'app_tools_candidates', lambda name: ())
    monkeypatch.setattr(st.shutil, 'which', lambda name: None)
    assert st.ocr(tmp_path) == 'skip'


def test_missing_ocr_installed(monkeypatch, tmp_path):
    monkeypatch.setattr(st, 'app_tools_candidates', lambda name: (tmp_path / 'missing.exe',))
    with pytest.raises(FileNotFoundError):
        st.ocr(tmp_path)


def test_installed_requires_rust(monkeypatch, tmp_path):
    monkeypatch.setattr(st, 'app_tools_candidates', lambda name: (tmp_path / 'tool',))
    monkeypatch.setenv('CMX_SESSION_BACKEND', 'python')
    probe = Mock(return_value=('fail', 'BACKEND', 'python-fallback'))
    monkeypatch.setattr(st, 'probe', probe)
    assert st.run_selftest() == 1
    assert all(call.args[2] == 'rust' for call in probe.call_args_list)


def test_bad_page_closes_book(monkeypatch, qapp, tmp_path):
    from PySide6.QtGui import QPixmap
    from reader_comix.formats import openers
    book = Mock(pages=[0])
    book.pixmap.return_value = QPixmap()
    monkeypatch.setattr(openers, 'open_document', lambda path: book)
    monkeypatch.setattr(st, 'fixture', lambda path: None)
    with monkeypatch.context() as patch:
        patch.setattr('PySide6.QtWidgets.QApplication', lambda args: qapp)
        with pytest.raises(RuntimeError):
            st.render('cbz', Path(tmp_path))
    book.close.assert_called_once()


def test_isolated_worker_keeps_active_dependencies(monkeypatch, tmp_path):
    packages = str(tmp_path / 'site-packages')
    monkeypatch.syspath_prepend(packages)
    monkeypatch.delenv('PYTHONPATH', raising=False)
    monkeypatch.setattr(st.site, 'ENABLE_USER_SITE', True)
    monkeypatch.setattr(st.site, 'getusersitepackages', lambda: packages)
    monkeypatch.setattr(st, 'app_tools_candidates', lambda name: ())
    run = Mock(return_value=subprocess.CompletedProcess([], 0, stdout=b'python\n'))
    monkeypatch.setattr(st.subprocess, 'run', run)
    st.probe('pdf', tmp_path, 'python', 2)
    env = run.call_args.kwargs['env']
    assert env['PYTHONPATH'] == packages and env['HOME'] == str(tmp_path)
    monkeypatch.setattr(st.site, 'ENABLE_USER_SITE', False)
    st.probe('pdf', tmp_path, 'python', 2)
    assert 'PYTHONPATH' not in run.call_args.kwargs['env']
