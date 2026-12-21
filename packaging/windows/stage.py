"""Build the offline Windows payload and compile the per-user setup."""
from pathlib import Path
from zipfile import ZipFile
import argparse
import hashlib
import os
import runpy
import shutil
import subprocess
import tempfile
import urllib.request
from build_native import stage_native
from payload_manifest import MANIFEST, write_payload_manifest, verify_payload, verify_sources
from build_launcher import build_launcher, check_pe_version

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VERSION = runpy.run_path(str(ROOT / 'reader_comix/__version__.py'))['__version__']
ASSETS = {
    'python.zip': ('https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip',
                   '4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3'),
    'seven.exe': ('https://www.7-zip.org/a/7z2501-x64.exe',
                  '78afa2a1c773caf3cf7edf62f857d2a8a5da55fb0fff5da416074c0d28b2b55f'),
    'tesseract.exe': ('https://github.com/tesseract-ocr/tesseract/releases/download/5.5.0/tesseract-ocr-w64-setup-5.5.0.20241111.exe',
                      'f3fc4236425b690c8be756f35793f77394ee004be0a6460a440c754d892f68bc'),
}
for filename, checksum in (
        ('eng.traineddata', '7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2'),
        ('por.traineddata', 'c4932b937207a9514b7514d518b931a99938c02a28a5a5a553f8599ed58b7deb'),
        ('LICENSE', 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30')):
    ASSETS['tessdata-LICENSE' if filename == 'LICENSE' else filename] = (
        'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/' + filename, checksum)

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def fetch(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for filename, (url, expected) in ASSETS.items():
        target = cache / filename
        if target.exists() and digest(target) == expected:
            continue
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as temp:
            partial = Path(temp.name)
        try:
            urllib.request.urlretrieve(url, partial)
            if digest(partial) != expected:
                raise ValueError(f'SHA-256 incorreto para {filename}')
            partial.replace(target)
        finally:
            partial.unlink(missing_ok=True)

def run(*args, **kwargs):
    subprocess.run([str(a) for a in args], check=True, **kwargs)

def prepare(payload, cache, archiver, launcher):
    runtime = payload / 'runtime'
    packages = runtime / 'packages'
    with ZipFile(cache / 'python.zip') as archive:
        archive.extractall(runtime)
    (runtime / 'python312._pth').write_text('python312.zip\n.\npackages\n..\n', encoding='ascii')
    run('uv', 'pip', 'install', '--target', packages, '--python-platform', 'x86_64-pc-windows-msvc',
        '--python-version', '3.12', '--only-binary', ':all:', '--require-hashes',
        '-r', HERE / 'requirements.lock')
    # Compiler intermediates are not loaded by Qt and can exceed MAX_PATH.
    for obj in (packages / 'PySide6' / 'qml').rglob('*.obj'):
        obj.unlink()
    for pattern in ('msvcp140*.dll', 'vcruntime140*.dll', 'concrt140.dll'):
        for dll in (packages / 'PySide6').glob(pattern):
            shutil.copy2(dll, runtime)
    # The Drive client only opens the v3 discovery document.
    for definition in (packages / 'googleapiclient/discovery_cache/documents').glob('*.json'):
        if definition.name != 'drive.v3.json':
            definition.unlink()
    shutil.copytree(ROOT / 'reader_comix', payload / 'reader_comix',
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    for path in (ROOT / 'main.py', launcher, ROOT / 'packaging/AVISOS_DISTRIBUICAO.md'):
        shutil.copy2(path, payload)
    stage_native(payload)
    with tempfile.TemporaryDirectory() as directory:
        extracted = Path(directory)
        for package, folder in [('seven.exe', '7-Zip'), ('tesseract.exe', 'Tesseract-OCR')]:
            source = extracted / folder
            run(archiver, 'x', '-y', '-o' + str(source), cache / package, stdout=subprocess.DEVNULL)
            dest = payload / 'tools' / folder
            dest.mkdir(parents=True)
            if package == 'seven.exe':
                for filename in ('7z.exe', '7z.dll', 'License.txt', 'readme.txt'):
                    shutil.copy2(source / filename, dest)
            else:
                for path in [source / 'tesseract.exe', *source.glob('*.dll')]:
                    shutil.copy2(path, dest)
                shutil.copytree(source / 'doc', dest / 'doc')
                shutil.copytree(source / 'tessdata', dest / 'tessdata', ignore=shutil.ignore_patterns('*.jar'))
                for lang in ('por', 'eng'):
                    shutil.copy2(cache / (lang + '.traineddata'), dest / 'tessdata')
                shutil.copy2(cache / 'tessdata-LICENSE', dest / 'doc')

def uninstall_list(payload, target):
    lines = []
    for p in sorted(payload.rglob('*'), key=lambda p: len(p.parts), reverse=True):
        relative = str(p.relative_to(payload)).replace(os.sep, '\\').replace('$', '$$')
        command = 'RMDir' if p.is_dir() else 'Delete'
        lines.append(f'{command} "$INSTDIR\\{relative}"')
    target.write_text('\n'.join(lines) + '\n', encoding='utf-8-sig')

def compile_installer(payload, build, out, version, source_commit, makensis):
    """Validate staged files and export the setup plus its exact manifest sidecar."""
    build, payload, out = Path(build), Path(payload), Path(out)
    check_pe_version(payload / 'ReaderComiX.exe', version)
    manifest = write_payload_manifest(payload, version, source_commit)
    verify_payload(payload, expected_version=version, expected_commit=source_commit)
    verify_sources(payload, ROOT)
    uninstall_list(payload, build / 'uninstall-files.nsh')
    name = f'ReaderComiX-{version}-Setup.exe'
    define = '/D' if os.name == 'nt' else '-D'
    run(makensis, define + 'BUILD=' + str(build), define + 'SETUP=' + str(build / name),
        define + 'VERSION=' + version, HERE / 'setup.nsi', cwd=HERE)
    check_pe_version(build / name, version)
    out.mkdir(parents=True, exist_ok=True)
    # Export only after successful compilation and validation.
    with tempfile.TemporaryDirectory(dir=out) as publish:
        directory = Path(publish)
        for source in (build / name, manifest):
            shutil.copyfile(source, directory / source.name)
        (directory / 'SHA256SUMS.txt').write_text(
            ''.join(f'{digest(directory / item)}  {item}\n' for item in (name, MANIFEST)),
            encoding='ascii')
        for item in (name, MANIFEST, 'SHA256SUMS.txt'):
            (directory / item).replace(out / item)
    return out / name


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache', type=Path, default=ROOT / 'build/downloads')
    parser.add_argument('--archiver', default='7z')
    parser.add_argument('--makensis', default='makensis')
    parser.add_argument('--windres', default='windres')
    parser.add_argument('--gcc', default='gcc')
    args = parser.parse_args()
    cache = args.cache.resolve()
    with tempfile.TemporaryDirectory(prefix='cmx') as directory:
        build = Path(directory)
        payload = build / 'payload'
        launcher = build_launcher(build / 'ReaderComiX.exe', VERSION, windres=args.windres, gcc=args.gcc)
        fetch(cache)
        prepare(payload, cache, args.archiver, launcher)
        compile_installer(payload, build, ROOT / 'release', VERSION, os.environ.get('GITHUB_SHA'), args.makensis)


if __name__ == '__main__':
    main()
