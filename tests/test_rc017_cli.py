"""CLI contracts in disposable subprocesses, without running the desktop."""
import os
from pathlib import Path
import sys
from zipfile import ZipFile

import pytest

from reader_comix.__version__ import __version__
from tests.isolation import run_python

ROOT = Path(__file__).resolve().parents[1]
GUARD = """
import runpy, sys
sys.modules['PySide6'] = None
sys.modules['reader_comix.legacy_app'] = None
runpy.run_path('main.py', run_name='__main__')
"""


def invoke(folder, *args, script=GUARD, optimized=False):
    flags = ['-O'] if optimized else []
    env = dict(os.environ, QT_QPA_PLATFORM='minimal', PYTHONIOENCODING='utf-8')
    return run_python([sys.executable, *flags, '-c', script, *args], cwd=ROOT,
                      env=env, profile=folder, timeout=15, capture_output=True,
                      text=True, encoding='utf-8')


@pytest.mark.parametrize('args', [
    ['--unknown-CANARY'], ['--ver'], ['CANARY.pdf'], ['--headless'],
    ['--diagnose'], ['--diagnose', ''], ['--diagnose', '--help'],
    ['--diagnose', 'a.zip', '--version'], ['--help', 'CANARY'],
    ['--version', '--version'], ['--headless', '--version'],
    ['--verify-bundle', '--diagnose'], ['--verify-bundle', '--headless', '--headless'],
    ['--diagnose', 'CANARY\n.zip'],
])
def test_invalid_usage(tmp_path, args):
    result = invoke(tmp_path, *args)
    assert result.returncode == 2 and not result.stdout
    assert '--help' in result.stderr and 'CANARY' not in result.stderr
    assert 'Traceback' not in result.stderr


@pytest.mark.parametrize('flag', ['-h', '--help', '--version'])
def test_info(tmp_path, flag):
    result = invoke(tmp_path, flag)
    assert result.returncode == 0 and not result.stderr
    if flag == '--version':
        assert result.stdout.strip() == __version__
    else:
        for option in ('--version', '--diagnose', '--verify-bundle', '--headless'):
            assert option in result.stdout


def test_unicode_and_no_overwrite(tmp_path):
    path = tmp_path / 'Diagnóstico de leitura 漫画.zip'
    result = invoke(tmp_path, '--diagnose', str(path))
    assert result.returncode == 0 and result.stdout.splitlines() == [str(path)]
    with ZipFile(path) as archive:
        assert archive.testzip() is None
    before = path.read_bytes()
    for target in (path, tmp_path / 'CANARY' / 'test.zip'):
        result = invoke(tmp_path, '--diagnose', str(target))
        assert result.returncode == 1 and not result.stdout
        assert 'CMX-STORAGE-001' in result.stderr and str(tmp_path) not in result.stderr
    assert path.read_bytes() == before


@pytest.mark.parametrize('args, expected', [
    (['--verify-bundle'], 'minimal'),
    (['--headless', '--verify-bundle'], 'offscreen'),
    (['--verify-bundle', '--headless'], 'offscreen'),
])
def test_verify_dispatch(tmp_path, args, expected):
    script = """
import os, sys, runpy, types
def verify():
    print(os.environ['QT_QPA_PLATFORM'], sys.flags.optimize)
    return 0
sys.modules['reader_comix.release_checks'] = types.SimpleNamespace(verify_bundle=verify)
runpy.run_path('main.py', run_name='__main__')
"""
    result = invoke(tmp_path, *args, script=script, optimized=True)
    assert result.returncode == 0 and result.stdout.strip() == expected + ' 1'


def test_real_verifier_rejects_missing_rust_optimized(tmp_path):
    script = """
import sys, runpy, importlib
from unittest.mock import patch
from reader_comix import release_checks
sys.modules['_cmx_sessions'] = None
with patch.object(importlib, 'import_module', return_value=None):
    runpy.run_path('main.py', run_name='__main__')
"""
    result = invoke(tmp_path, '--verify-bundle', script=script, optimized=True)
    assert result.returncode == 1 and 'CMX-STARTUP-001' in result.stderr
    assert 'Traceback' not in result.stderr


def test_gui_preserves_platform(tmp_path):
    script = """
import os, runpy, sys, types
def launch():
    print(os.environ['QT_QPA_PLATFORM'])
sys.modules['reader_comix.legacy_app'] = types.SimpleNamespace(main=launch)
runpy.run_path('main.py', run_name='__main__')
"""
    result = invoke(tmp_path, script=script)
    assert result.returncode == 0 and result.stdout.strip() == 'minimal'


def test_windowless_invalid(tmp_path):
    script = """
import sys, runpy
sys.stdout = sys.stderr = None
sys.platform = 'win32'
runpy.run_path('main.py', run_name='__main__')
"""
    result = invoke(tmp_path, '--CANARY', script=script)
    assert result.returncode == 2
    log = (tmp_path / 'localappdata/CMX/logs/reader.log').read_text('utf8')
    assert 'CMX-STARTUP-001' in log and 'CANARY' not in log
