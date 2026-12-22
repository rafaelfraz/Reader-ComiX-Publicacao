"""The QA gate must reject partial, substituted and failing offline checks."""
import json
import subprocess

import pytest

from tests import rc019_gate as qa


def response():
    return [dict(check=kind, version='2.1.1', ms=1, requested='rust', backend='rust',
                 status='pass', code='CMX-SELFTEST-OK') for kind in qa.CHECKS]


def result(rows, code=0):
    return subprocess.CompletedProcess([], code, '\n'.join(map(json.dumps, rows)), '')


@pytest.mark.parametrize('change', [
    {'status': 'fail'}, {'check': 'session'}, {'version': '0.1.0'},
    {'backend': 'python-fallback'}, {'ms': -1}, {'requested': 'python'}, {'private': 'CANARY'},
])
def test_reject_invalid(change):
    rows = response()
    rows[1].update(change)
    with pytest.raises(ValueError):
        qa.validate(result(rows), 'rust', True, '2.1.1')


def test_only_source_can_skip_missing_ocr():
    rows = response()
    rows[-1].update(status='skip', code='CMX-SELFTEST-OCR_UNAVAILABLE')
    assert qa.validate(result(rows), 'rust', False, '2.1.1') == rows
    with pytest.raises(ValueError):
        qa.validate(result(rows), 'rust', True, '2.1.1')


@pytest.mark.parametrize('failure', ['exit', 'missing', 'timeout'])
def test_gate_returns_failure_for_broken_selftest(tmp_path, monkeypatch, failure):
    def run(cmd, **kwargs):
        if '--version' in cmd:
            return subprocess.CompletedProcess(cmd, 0, '2.1.1\n', '')
        if failure == 'timeout':
            raise subprocess.TimeoutExpired(cmd, 110)
        return result(response()[:-1] if failure == 'missing' else response(), int(failure == 'exit'))
    monkeypatch.setattr(qa.subprocess, 'run', run)
    report = tmp_path / 'negative.json'
    assert qa.gate('rust', report, 'a' * 40, tmp_path) == 1
    assert json.loads(report.read_text())['status'] == 'failed'


def test_real_gate_rejects_failed_cli(tmp_path, monkeypatch):
    # Exercise a real subprocess, with a failing, disposable stand-in for the application.
    (tmp_path / 'main.py').write_text(
        "import sys\nif '--version' in sys.argv: print('2.1.1')\nelse: raise SystemExit(1)\n")
    monkeypatch.setattr(qa, 'ROOT', tmp_path)
    monkeypatch.setattr(qa, 'BOOT', "import runpy; runpy.run_path('main.py', run_name='__main__')")
    report = tmp_path / 'controlled.json'
    assert qa.gate('python', report, 'b'*40) == 1
    assert json.loads(report.read_text())['exit'] == 1


def test_installed_rejects_checkout(tmp_path):
    assert qa.gate('rust', tmp_path / 'out.json', 'a'*40, qa.ROOT) == 1


def test_ci_contract():
    workflows = qa.ROOT / '.github/workflows'
    quality = (workflows / 'quality.yml').read_text('utf-8')
    installer = (workflows / 'windows-pr2-installer.yml').read_text('utf-8')
    assert 'rc019_gate.py --backend ${{ matrix.backend }}' in quality
    assert 'rc019_gate.py --backend rust --sha $env:GITHUB_SHA --payload $dir' in installer
    assert installer.index('payload_manifest.py verify') < installer.index('rc019_gate.py') < installer.index('smoke_windows.ps1')
    for text in (quality, installer):
        assert 'contents: read' in text and 'contents: write' not in text
