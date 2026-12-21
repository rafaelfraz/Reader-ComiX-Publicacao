"""RC-002: reproduce the original missing-font modal with a hard timeout.

Use the Python interpreter that has the locked Reader Comix Qt/PDF dependencies.
No personal profile, settings, books, or credentials are used.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

CHILD = r"""
import faulthandler, json, os, sys, unittest
from pathlib import Path
from unittest.mock import patch
from PySide6 import __version__ as qt_version
from PySide6.QtCore import QSettings
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QMessageBox
from PIL import __version__ as pillow_version
import pymupdf

profile = Path(os.environ["LOCALAPPDATA"])
QSettings.setDefaultFormat(QSettings.Format.IniFormat)
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(profile / "qt-user"))
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.SystemScope, str(profile / "qt-system"))
app = QApplication([])
families = QFontDatabase.families()
print("RC002_EVENT " + json.dumps({
    "event": "fonts", "count": len(families), "arial": "Arial" in families,
    "qpa": app.platformName(), "qt": qt_version, "pymupdf": pymupdf.__version__,
    "pillow": pillow_version,
}), flush=True)
mode = sys.argv[1]
if mode == "font-probe":
    raise SystemExit(0)
from reader_comix.reading.appearance import reading_font_family
print("RC002_EVENT " + json.dumps({"event": "font_resolution", "Arial": reading_font_family("Arial")}), flush=True)
original_warning = QMessageBox.warning

def observe_warning(parent, title, message, *a, **kw):
    print("RC002_EVENT " + json.dumps({
        "event": "modal_warning", "title": str(title), "message": str(message),
        "forwarded_to_real_qt": mode == "modal-real",
    }, ensure_ascii=True), flush=True)
    if mode == "modal-real":
        return original_warning(parent, title, message, *a, **kw)
    return QMessageBox.StandardButton.Ok

faulthandler.dump_traceback_later(8, repeat=False)
with patch.object(QMessageBox, "warning", side_effect=observe_warning):
    if len(sys.argv) > 2:
        import importlib.util
        spec = importlib.util.spec_from_file_location("rc002_reference_test", sys.argv[2])
        reference = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = reference
        spec.loader.exec_module(reference)
        suite = unittest.defaultTestLoader.loadTestsFromName("Lifecycle.test_modes", reference)
    else:
        suite = unittest.defaultTestLoader.loadTestsFromName("tests.test_pdf011_sessions.Lifecycle.test_modes")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
faulthandler.cancel_dump_traceback_later()
raise SystemExit(0 if result.wasSuccessful() else 1)
"""


def run_case(root: Path, mode: str, qpa: str, limit: int, test_file: Path | None = None) -> dict:
    with tempfile.TemporaryDirectory(prefix="cmx-rc002-") as temp:
        profile = Path(temp)
        env = {**os.environ, "QT_QPA_PLATFORM": qpa,
               "CMX_SESSION_BACKEND": "python", "PYTHONDONTWRITEBYTECODE": "1",
               "PYTHONIOENCODING": "utf-8"}
        for key in ("LOCALAPPDATA", "APPDATA", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
            path = profile / key.lower()
            path.mkdir()
            env[key] = str(path)
        command = [sys.executable, "-u", "-c", CHILD, mode]
        if test_file is not None:
            command.append(str(test_file.resolve()))
        start = time.perf_counter()
        try:
            proc = subprocess.run(command, cwd=root, env=env, capture_output=True,
                                  timeout=limit, text=True, encoding="utf-8", errors="replace")
            out, err, code, timed_out = proc.stdout, proc.stderr, proc.returncode, False
        except subprocess.TimeoutExpired as exc:
            out = exc.stdout or b""
            err = exc.stderr or b""
            if isinstance(out, bytes):
                out = out.decode("utf-8", errors="replace")
            if isinstance(err, bytes):
                err = err.decode("utf-8", errors="replace")
            code, timed_out = None, True
        events = [json.loads(line.removeprefix("RC002_EVENT ")) for line in out.splitlines()
                  if line.startswith("RC002_EVENT ")]
        return {"mode": mode, "qpa": qpa, "timeout_seconds": limit,
                "timed_out": timed_out, "exit_code": code,
                "elapsed_s": round(time.perf_counter()-start, 3),
                "events": events, "stdout": out, "stderr": err}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--test-file", type=Path, help="Run an immutable reference test against this source root")
    parser.add_argument("--qpa", default="offscreen")
    parser.add_argument("--case", choices=("font-probe", "modal-real", "modal-intercept", "all"), default="all")
    parser.add_argument("--timeout", default=18, type=int)
    args = parser.parse_args()
    if args.timeout < 10:
        parser.error("timeout must be at least ten seconds")
    root = args.root.resolve()
    files = ["reader_comix/reading/appearance.py", "reader_comix/formats/epub.py",
             "reader_comix/legacy_app.py", "tests/test_pdf011_sessions.py",
             "samples/PDF_misto_PR2_passo3B.pdf"]
    meta = {"root": root.name, "python": sys.version, "os": platform.platform(),
            "source_sha256": {name: sha256(root / name) for name in files}, "cases": []}
    if args.test_file:
        meta["reference_test"] = {"name": args.test_file.name, "sha256": sha256(args.test_file)}
    modes = ("font-probe", "modal-intercept", "modal-real") if args.case == "all" else (args.case,)
    for mode in modes:
        result = run_case(root, mode, args.qpa, args.timeout, args.test_file)
        meta["cases"].append(result)
        print(json.dumps({key: value for key, value in result.items() if key not in ("stdout", "stderr")}, ensure_ascii=True), flush=True)
        if mode != "font-probe":
            print(result["stderr"][-4000:], flush=True)
    out = args.out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Report:", out)


if __name__ == "__main__":
    main()

