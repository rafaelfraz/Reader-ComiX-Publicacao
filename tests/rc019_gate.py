"""Validate the selftest in the selected runtime, outside the checkout for installs."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ('session', 'pdf', 'epub', 'cbz', 'drive-local', 'ocr')
BOOT = """
import os, runpy, sys
from pathlib import Path
root = Path(sys.argv[1]).resolve()
installed = sys.argv[2] == 'installed'
if installed:
    if Path(sys.executable).resolve() != (root/'runtime/python.exe').resolve():
        raise SystemExit(10)
    if any(not Path(p).resolve().is_relative_to(root) for p in sys.path):
        raise SystemExit(11)
from reader_comix import selftest
if Path(selftest.__file__).resolve() != root/'reader_comix/selftest.py':
    raise SystemExit(12)
if os.environ['CMX_SESSION_BACKEND'] == 'rust':
    import _cmx_sessions
    if Path(_cmx_sessions.__file__).resolve().parent != root:
        raise SystemExit(13)
if installed:
    from PySide6 import QtPdf
    if not Path(QtPdf.__file__).resolve().is_relative_to(root):
        raise SystemExit(14)
sys.argv = [str(root/'main.py'), '--selftest', '--headless']
runpy.run_path(sys.argv[0], run_name='__main__')
"""


def validate(result, backend, installed, version):
    if result.returncode or result.stderr.strip():
        raise ValueError('selftest process')
    rows = [json.loads(line) for line in result.stdout.splitlines()]
    if len(rows) != len(CHECKS):
        raise ValueError('incomplete')
    for kind, row in zip(CHECKS, rows):
        if set(row) != {'check', 'status', 'code', 'ms', 'version', 'backend', 'requested'}:
            raise ValueError('schema')
        if (row['check'] != kind or row['version'] != version or row['requested'] != backend
                or row['backend'] != backend or type(row['ms']) is not int or row['ms'] < 0):
            raise ValueError('identity')
        if kind == 'ocr' and not installed and row['status'] == 'skip' and row['code'] == 'CMX-SELFTEST-OCR_UNAVAILABLE':
            continue
        if row['status'] != 'pass' or row['code'] != 'CMX-SELFTEST-OK':
            raise ValueError('check')
    return rows


def gate(backend, output, commit, payload=None):
    installed = payload is not None
    root = payload.resolve() if installed else ROOT
    exe = root / 'runtime/python.exe' if installed else Path(sys.executable)
    report = dict(status='failed', backend=backend, installed=installed, sha=commit)
    output.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CMX_SESSION_BACKEND=backend, QT_QPA_PLATFORM='offscreen',
               PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')
    if installed:
        env.pop('PYTHONPATH', None)
        env.pop('PYTHONHOME', None)
    try:
        if not re.fullmatch('[0-9a-f]{40}', commit) or (installed and (backend != 'rust' or root == ROOT)):
            raise ValueError('configuration')
        options = dict(cwd=root, env=env, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, encoding='utf-8')
        version = subprocess.run([str(exe), '-B', 'main.py', '--version'], timeout=20, **options)
        if version.returncode or not re.fullmatch(r'\d+\.\d+\.\d+', version.stdout.strip()):
            raise ValueError('version')
        result = subprocess.run([str(exe), '-B', '-O', '-c', BOOT, str(root),
                                 'installed' if installed else 'source'], timeout=110, **options)
        report['exit'] = result.returncode
        print(f'Selftest exit={result.returncode} stderr={bool(result.stderr.strip())}')
        if result.returncode:
            for line in result.stdout.splitlines():
                row = json.loads(line)
                if isinstance(row, dict) and row.get('check') in CHECKS and row.get('status') == 'fail':
                    check = row['check']
                    report.setdefault('failed_checks', []).append(check)
                    print('Failed check:', check)
        report['checks'] = validate(result, backend, installed, version.stdout.strip())
        report['status'] = 'passed'
    except (ValueError, OSError, subprocess.TimeoutExpired, TypeError, KeyError):
        print('CMX-QA-SELFTEST-FAILED', file=sys.stderr)
    output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    return int(report['status'] != 'passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--backend', required=True, choices=('python', 'rust'))
    parser.add_argument('--payload', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--sha', required=True)
    args = parser.parse_args()
    raise SystemExit(gate(args.backend, args.output, args.sha, args.payload))
