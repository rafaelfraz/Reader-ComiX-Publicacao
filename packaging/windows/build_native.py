"""Build and stage the locked Windows session extension and dependency notices."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / 'native/cmx_sessions/Cargo.toml'


def stage_native(payload):
    env = {**os.environ, 'PYO3_PYTHON': sys.executable}
    target = ROOT / 'build/native-sessions'
    cmd = ['cargo', 'build', '--release', '--locked', '--manifest-path', str(MANIFEST),
           '--target-dir', str(target)]
    subprocess.run(cmd, check=True, env=env)
    shutil.copy2(target / 'release/_cmx_sessions.dll', payload / '_cmx_sessions.pyd')
    meta = json.loads(subprocess.check_output(
        ['cargo', 'metadata', '--locked', '--format-version', '1', '--manifest-path', str(MANIFEST)],
        env=env))
    for crate in meta['packages']:
        if crate['source'] is None:
            continue
        folder = Path(crate['manifest_path']).parent
        licenses = [p for p in folder.iterdir() if p.is_file() and
                    p.name.upper().startswith(('LICENSE', 'LICENCE', 'COPYING', 'NOTICE'))]
        if not licenses:
            raise RuntimeError('Missing license for ' + crate['name'])
        dest = payload / 'native-licenses' / (crate['name'] + '-' + crate['version'])
        dest.mkdir(parents=True, exist_ok=True)
        for p in licenses:
            shutil.copy2(p, dest / p.name)
