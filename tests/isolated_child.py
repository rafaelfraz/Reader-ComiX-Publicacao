"""Bootstrap only inside a subprocess launched by tests.isolation."""
import os
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.isolation import configure_qt


def main():
    qt, mode, target, *args = sys.argv[1:]
    profile = os.environ.get("CMX_TEST_PROFILE")
    if not profile:
        raise SystemExit("Missing isolated test profile")
    if qt == "qt":
        configure_qt(profile)
    elif qt != "plain":
        raise SystemExit("Invalid Qt mode")
    if mode == "code":
        sys.argv = ["-c", *args]
        namespace = {"__name__": "__main__", "__package__": None}
        exec(compile(target, "<test code>", "exec"), namespace)
    elif mode == "module":
        sys.argv = [target, *args]
        runpy.run_module(target, run_name="__main__", alter_sys=True)
    elif mode == "script":
        path = Path(target).resolve()
        if not path.is_relative_to(ROOT):
            raise SystemExit("Test script is outside the project")
        sys.path.insert(0, str(path.parent))
        sys.argv = [str(path), *args]
        runpy.run_path(str(path), run_name="__main__")
    else:
        raise SystemExit("Invalid test mode")


if __name__ == "__main__":
    main()
