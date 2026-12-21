import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from zipfile import ZipFile

from reader_comix.__version__ import __version__
from tests.isolation import run_python

ROOT = Path(__file__).resolve().parents[1]


class DiagnosticsTests(unittest.TestCase):
    def test_version_without_gui(self):
        result = run_python([sys.executable, str(ROOT / "main.py"), "--version"],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), __version__)

    def test_local_log_and_export_exclude_exception_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            probe = """
from reader_comix.runtime_log import report_error
report_error('CMX-TEST-001', ValueError('private-example-token'))
"""
            env = {**os.environ, "LOCALAPPDATA": tmp, "PYTHONPATH": str(ROOT)}
            result = run_python([sys.executable, "-c", probe], cwd=ROOT, env=env, profile=tmp,
                                    capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = root / "diagnostics.zip"
            result = run_python([sys.executable, str(ROOT / "main.py"), "--diagnose", str(output)],
                                    env=env, profile=tmp, capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            with ZipFile(output) as archive:
                self.assertEqual(set(archive.namelist()), {"environment.json", "reader.log"})
                metadata = json.loads(archive.read("environment.json"))
                self.assertEqual(metadata["version"], __version__)
                log = archive.read("reader.log").decode()
                self.assertIn("CMX-TEST-001 exception=ValueError", log)
                self.assertNotIn("private-example-token", log)

    def test_manifest_hashes_payload_and_is_repeatable(self):
        write_manifest = runpy.run_path(str(ROOT / "packaging/windows/payload_manifest.py"))["write_payload_manifest"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "book.txt").write_bytes(b"synthetic fixture")
            manifest = write_manifest(root, __version__, "a" * 40)
            original = manifest.read_bytes()
            result = json.loads(original)
            self.assertEqual(result["source_commit"], "a" * 40)
            self.assertEqual(result["files"], [{"path": "book.txt", "bytes": 17,
                                                "sha256": hashlib.sha256(b"synthetic fixture").hexdigest()}])
            write_manifest(root, __version__, "a" * 40)
            self.assertEqual(manifest.read_bytes(), original)
