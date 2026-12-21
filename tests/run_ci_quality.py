"""Run bounded CI quality checks and emit an auditable per-backend report."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import runpy
import subprocess
from subprocess import run as execute
import sys
import time
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.isolation import run_python

PROBE = """
import json
from PySide6.QtCore import qVersion
from PySide6.QtWidgets import QApplication
from reader_comix.reading.document_session import create
from reader_comix.reading.page_queue import planner, python_next
app = QApplication([])
print(json.dumps({"backend": create()[1], "native_planner": planner() is not python_next,
                  "qt": qVersion(), "qpa": app.platformName()}))
"""


def summarize_junit(path):
    root = ElementTree.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    if not suites or root.tag not in ("testsuite", "testsuites"):
        raise ValueError("Missing JUnit test suite")
    counts = dict(tests=0, failures=0, errors=0, skipped=0)
    for suite in suites:
        for key in counts:
            count = int(suite.attrib[key])
            if count < 0:
                raise ValueError("Negative JUnit count")
            counts[key] += count
    passed = counts["tests"] - counts["failures"] - counts["errors"] - counts["skipped"]
    if passed < 0:
        raise ValueError("Inconsistent JUnit counts")
    counts["passed"] = passed
    return counts


def passing(counts):
    return counts["passed"] > 0 and counts["failures"] == 0 and counts["errors"] == 0


def report_summary(report):
    counts = report.get("tests") or {}
    checks = report["checks"]
    return ("### Reader Comix quality: " + report["requested_backend"] + "\n\n"
            + f"- Result: **{report['status']}**\n"
            + f"- Version: {report.get('version') or 'unverified'}\n"
            + f"- Backend: {report.get('runtime', {}).get('backend', 'unverified')}\n"
            + f"- Passed / skipped / failures / errors: "
            + " / ".join(str(counts.get(k, "n/a")) for k in ("passed", "skipped", "failures", "errors")) + "\n"
            + "".join(f"- {name}: {result}\n" for name, result in checks.items()))


def run(backend, output, suite_timeout):
    output = Path(output).resolve()
    # A previous pass must never be mistaken for a new result.
    output.mkdir(parents=True, exist_ok=False)
    junit = output / "junit.xml"
    report = {"schema": 1, "status": "failed", "requested_backend": backend,
              "source_commit": os.environ.get("GITHUB_SHA"),
              "python": platform.python_version(), "os": platform.system(),
              "architecture": platform.machine(), "checks": {}}
    env = dict(os.environ, CMX_SESSION_BACKEND=backend, QT_QPA_PLATFORM="offscreen",
               PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    start = time.monotonic()
    phase = "runtime"
    try:
        result = run_python([sys.executable, "-c", PROBE], qt=True, env=env,
                            timeout=60, capture_output=True, text=True, encoding="utf-8")
        if result.returncode != 0:
            print(result.stderr, file=sys.stderr)
            raise RuntimeError("Runtime probe failed")
        runtime = json.loads(result.stdout)
        report["runtime"] = runtime
        if (runtime["backend"] != backend or runtime["native_planner"] != (backend == "rust")
                or runtime["qpa"] != "offscreen"):
            raise RuntimeError("Backend, native planner or QPA does not match request")
        report["checks"][phase] = "passed"
        phase = "version"
        version = runpy.run_path(str(ROOT / "reader_comix/__version__.py"))["__version__"]
        result = execute([sys.executable, str(ROOT / "main.py"), "--version"],
                                cwd=ROOT, env=env, timeout=30, capture_output=True,
                                text=True, encoding="utf-8")
        if (result.returncode != 0 or result.stdout.strip() != version or
                not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version)):
            raise RuntimeError("Version command mismatch")
        report["version"] = version
        report["checks"][phase] = "passed"
        phase = "lint"
        result = execute([sys.executable, "-m", "ruff", "check", "--select",
                                 "E9,F63,F7,F82", "reader_comix", "main.py", "tests", "packaging/windows"],
                                cwd=ROOT, env=env, timeout=120)
        report["lint_exit"] = result.returncode
        if result.returncode:
            raise RuntimeError("Critical lint failed")
        report["checks"][phase] = "passed"
        phase = "suite"
        result = execute([sys.executable, str(ROOT / "tests/run_pytest.py"),
                                 "--backend", backend, "--suite-timeout", str(suite_timeout),
                                 "--", "-q", "--junitxml", str(junit)],
                                cwd=ROOT, env=env, timeout=suite_timeout + 60)
        report["pytest_exit"] = result.returncode
        if junit.is_file():
            report["tests"] = summarize_junit(junit)
        if result.returncode != 0:
            raise RuntimeError("Pytest failed or timed out")
        if "tests" not in report or not passing(report["tests"]):
            raise RuntimeError("JUnit missing, empty, entirely skipped, or failing")
        report["checks"][phase] = "passed"
        report["status"] = "passed"
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.TimeoutExpired, ElementTree.ParseError) as exc:
        report["checks"][phase] = "failed"
        report["error_type"] = type(exc).__name__
        print(f"Quality check failed in {phase}: {exc}", file=sys.stderr)
    finally:
        report["seconds"] = round(time.monotonic() - start, 3)
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        summary = report_summary(report)
        (output / "summary.md").write_text(summary, encoding="utf-8")
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
                stream.write(summary)
        print(summary)
    return 0 if report["status"] == "passed" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("python", "rust"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--suite-timeout", type=int, default=1500)
    args = parser.parse_args()
    if args.suite_timeout <= 0:
        parser.error("suite timeout must be positive")
    return run(args.backend, args.output, args.suite_timeout)


if __name__ == "__main__":
    raise SystemExit(main())
