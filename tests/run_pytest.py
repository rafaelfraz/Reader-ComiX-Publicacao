"""Start pytest in a bounded process, isolated even before plugin imports."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.isolation import run_python


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("python", "rust"), required=True)
    parser.add_argument("--suite-timeout", type=int, default=1500)
    parser.add_argument("pytest_args", nargs=argparse.REMAINDER)
    options = parser.parse_args()
    args = options.pytest_args
    if args and args[0] == "--":
        args = args[1:]
    env = dict(os.environ, CMX_SESSION_BACKEND=options.backend)
    print(f"Reader Comix QA: requested backend={options.backend}", flush=True)
    try:
        result = run_python([sys.executable, "-m", "pytest", *args],
                            qt=True, env=env, timeout=options.suite_timeout)
    except subprocess.TimeoutExpired:
        print("Reader Comix QA suite exceeded its time limit", file=sys.stderr)
        return 124
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
