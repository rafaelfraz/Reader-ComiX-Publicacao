"""Bounded, reproducible unittest QA without pytest or a personal profile."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.isolation import run_python


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--module-timeout", type=int, default=150)
    parser.add_argument("modules", nargs="*")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    modules = args.modules or sorted(p.stem for p in (ROOT / "tests").glob("test_*.py"))
    results = []
    for name in modules:
        if not re.fullmatch(r"test_[a-zA-Z0-9_]+", name):
            parser.error("Invalid test module: " + name)
        start = time.monotonic()
        try:
            completed = run_python([sys.executable, "tests/qa_module.py", "tests." + name],
                                   qt=True, timeout=args.module_timeout,
                                   capture_output=True, text=True, encoding="utf-8",
                                   errors="replace")
            log = completed.stdout + "\n" + completed.stderr
            match = re.search(r"Ran (\d+) tests?", log)
            count = int(match.group(1)) if match else None
            skips = len(re.findall(r" \.\.\. skipped ", log))
            failed = len(re.findall(r" \.\.\. (?:FAIL|ERROR)\s*$", log, re.M))
            status = ("pass" if completed.returncode == 0 and count else "fail")
            record = dict(module=name, status=status, ran=count, skipped=skips,
                          failed=failed, returncode=completed.returncode)
        except subprocess.TimeoutExpired as error:
            log = str(error) + "\n" + str(error.stdout) + "\n" + str(error.stderr)
            record = dict(module=name, status="timeout", ran=None, skipped=None,
                          failed=None, returncode=None)
        record["seconds"] = round(time.monotonic() - start, 3)
        (args.output / (name + ".log")).write_text(log, encoding="utf-8")
        results.append(record)
        (args.output / "report.json").write_text(
            json.dumps(results, indent=2) + "\n", encoding="utf-8")
        print(record, flush=True)
    return 0 if all(r["status"] == "pass" for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
