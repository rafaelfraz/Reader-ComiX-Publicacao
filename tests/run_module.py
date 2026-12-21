"""Compatibility entry point for an isolated legacy GUI test module."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.isolation import run_python


if __name__ == "__main__":
    if len(sys.argv) < 2 or not sys.argv[1].startswith("tests.test_"):
        raise SystemExit("Invalid test module")
    result = run_python([sys.executable, "-m", *sys.argv[1:]], qt=True, timeout=90)
    raise SystemExit(result.returncode)
