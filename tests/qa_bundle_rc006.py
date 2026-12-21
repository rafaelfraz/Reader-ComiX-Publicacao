"""Compare the official extracted bundle with candidate verify-bundle code.

Uses the actual embedded interpreter and real auxiliary tools, with isolated
settings and a controlled fault injected only inside each test process.
Never executes an installer or modifies the supplied payload.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.isolation import profile_environment

PROBE = r"""
import json, os, runpy, sys
from pathlib import Path
isolation, source, case = sys.argv[1:]
source = Path(source).resolve()
sys.path.insert(0, str(source))
runpy.run_path(isolation)["configure_qt"](Path(os.environ["CMX_TEST_PROFILE"]))
import reader_comix
from reader_comix.reading import document_session, page_queue
import _cmx_sessions as native
if Path(reader_comix.__file__).resolve().parent != source / "reader_comix":
    raise RuntimeError("Wrong Reader source loaded")
if document_session.create()[1] != "rust" or page_queue.planner() is page_queue.python_next:
    raise RuntimeError("The control requires the actual native extension")
if case == "missing-session":
    sys.modules["_cmx_sessions"] = None
elif case == "missing-planner":
    del native.next_page
elif case != "intact":
    raise RuntimeError("Unknown case")
actual = document_session.create()[1]
native_planner = page_queue.planner() is not page_queue.python_next
print(json.dumps({"backend": actual, "native_planner": native_planner,
                  "optimized": sys.flags.optimize, "source": str(source),
                  "native_file": str(native.__file__)}), flush=True)
sys.argv = [str(source / "main.py"), "--verify-bundle"]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def verify(payload, baseline, output):
    exe = payload / "runtime/python.exe"
    extension = payload / "_cmx_sessions.pyd"
    for path in (exe, extension, payload/"tools/7-Zip/7z.exe",
                 payload/"tools/Tesseract-OCR/tesseract.exe"):
        if not path.is_file():
            raise FileNotFoundError(path)
    with extension.open("rb") as f:
        binary_hash = hashlib.file_digest(f, "sha256").hexdigest()
    results = []
    output.mkdir(parents=True, exist_ok=True)
    for version, source in (("baseline", baseline), ("candidate", ROOT)):
        for optimization in (0, 1):
            for case in ("intact", "missing-session", "missing-planner"):
                flags = ["-O"] if optimization else []
                expected = 0 if case == "intact" or (version == "baseline" and optimization) else 1
                expected_backend = "python-fallback" if case == "missing-session" else "rust"
                expected_planner = case == "intact"
                expected_error = {"missing-session": "Rust session extension missing",
                                  "missing-planner": "Rust page planner missing"}.get(case)
                start = time.monotonic()
                with TemporaryDirectory(prefix="cmx-bundle-", ignore_cleanup_errors=True) as profile:
                    env = profile_environment(profile, dict(os.environ, CMX_SESSION_BACKEND="rust",
                                                             QT_QPA_PLATFORM="offscreen", PYTHONUTF8="1"))
                    # The interpreter has an isolated _pth configuration. No
                    # development dependency directories are added to sys.path.
                    command = [str(exe), "-B", *flags, "-c", PROBE,
                               str(ROOT/"tests/isolation.py"), str(source), case]
                    try:
                        proc = subprocess.run(command, cwd=source, env=env, capture_output=True,
                                              text=True, encoding="utf-8", errors="replace", timeout=100)
                        log = proc.stdout + "\n" + proc.stderr
                        try:
                            observed = json.loads(proc.stdout.splitlines()[0])
                        except (IndexError, ValueError):
                            observed = None
                        matched = (proc.returncode == expected and observed is not None
                                   and observed["backend"] == expected_backend
                                   and observed["native_planner"] == expected_planner
                                   and observed["optimized"] == optimization
                                   and (expected == 0 or expected_error in log))
                        record = dict(version=version, optimization=optimization, case=case,
                                      returncode=proc.returncode, expected_returncode=expected,
                                      matched=matched, observed=observed)
                    except subprocess.TimeoutExpired as exc:
                        log = str(exc)
                        record = dict(version=version, optimization=optimization, case=case,
                                      returncode=None, expected_returncode=expected, matched=False,
                                      observed=None)
                record["seconds"] = round(time.monotonic()-start, 3)
                (output/f"{version}-O{optimization}-{case}.log").write_text(log, encoding="utf-8")
                results.append(record)
                (output/"report.json").write_text(json.dumps({"native_sha256": binary_hash,
                    "results": results}, indent=2)+"\n", encoding="utf-8")
                print(json.dumps(record), flush=True)
    return 0 if all(r["matched"] for r in results) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payload", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(verify(args.payload.resolve(), args.baseline.resolve(), args.output.resolve()))
