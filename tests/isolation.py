"""One bounded, isolated process launcher for Reader Comix tests."""
from contextlib import contextmanager
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PROFILE_KEYS = ("LOCALAPPDATA", "APPDATA", "HOME", "USERPROFILE",
                "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME",
                "TEMP", "TMP")


def profile_environment(profile, env=None):
    """Build a copy, never modify the caller's environment."""
    profile = Path(profile).resolve()
    result = dict(os.environ if env is None else env)
    for key in PROFILE_KEYS:
        directory = profile / key.lower()
        directory.mkdir(parents=True, exist_ok=True)
        result[key] = str(directory)
    result["CMX_TEST_PROFILE"] = str(profile)
    result["PYTHON_KEYRING_BACKEND"] = "keyring.backends.null.Keyring"
    result["PYTHONDONTWRITEBYTECODE"] = "1"
    result.setdefault("QT_QPA_PLATFORM", "offscreen")
    return result


def configure_qt(profile):
    """Force every Python QSettings constructor onto isolated INI files.

    The organization/application overload ignores setDefaultFormat on Windows.
    Configure the real class and replace the public constructor *before*
    importing Reader. Unexpected native formats fail closed.
    """
    from PySide6 import QtCore
    settings = QtCore.QSettings
    if not getattr(settings, "_cmx_isolated", False):
        native = settings

        class IsolatedSettings(native):
            _cmx_isolated = True

            def __init__(self, *args, **kwargs):
                ini, user = native.Format.IniFormat, native.Scope.UserScope
                if kwargs:
                    raise TypeError("Use positional QSettings arguments in isolated tests")
                if args and isinstance(args[0], native.Format):
                    if args[0] != ini:
                        raise ValueError("Native QSettings forbidden in tests")
                elif args and isinstance(args[0], native.Scope):
                    args = (ini, *args)
                elif args and isinstance(args[0], str):
                    if len(args) >= 2 and isinstance(args[1], native.Format):
                        if args[1] != ini or not Path(args[0]).resolve().is_relative_to(
                                Path(os.environ["CMX_TEST_PROFILE"]).resolve()):
                            raise ValueError("QSettings file outside test profile or native format")
                    else:
                        args = (ini, user, *args)
                else:
                    args = (ini, user, QtCore.QCoreApplication.organizationName(),
                            QtCore.QCoreApplication.applicationName(), *args)
                super().__init__(*args)
                if self.format() != ini or not Path(self.fileName()).resolve().is_relative_to(
                        Path(os.environ["CMX_TEST_PROFILE"]).resolve()):
                    raise RuntimeError("QSettings escaped test profile")

        QtCore.QSettings = IsolatedSettings
        settings = IsolatedSettings
    profile = Path(profile)
    settings.setDefaultFormat(settings.Format.IniFormat)
    for scope, name in ((settings.Scope.UserScope, "qt-user"),
                        (settings.Scope.SystemScope, "qt-system")):
        path = profile / name
        path.mkdir(parents=True, exist_ok=True)
        settings.setPath(settings.Format.IniFormat, scope, str(path))


@contextmanager
def process_profile(profile, *, qt=True, restore_qt_to=None):
    """Used by the test process before collection or an individual test."""
    env = profile_environment(profile)
    keys = (*PROFILE_KEYS, "CMX_TEST_PROFILE", "PYTHON_KEYRING_BACKEND",
            "QT_QPA_PLATFORM", "PYTHONDONTWRITEBYTECODE")
    old = {key: os.environ.get(key) for key in keys}
    old_tempdir = tempfile.tempdir
    try:
        os.environ.update({key: env[key] for key in keys})
        tempfile.tempdir = None
        if qt:
            configure_qt(profile)
        yield
    finally:
        tempfile.tempdir = old_tempdir
        if qt and restore_qt_to is not None:
            configure_qt(restore_qt_to)
        for key, value in old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def run_python(args, *, qt=False, profile=None, timeout=45, env=None, cwd=None, **kwargs):
    """Launch a Python code/script/module in a separate temporary profile.

    The explicit bootstrap inserts the project root even with an embedded
    interpreter. Qt is initialized only for real Qt tests; stub-based scripts
    can still provide their own fake modules. All callers have a finite timeout.
    Shared profiles must be explicitly supplied by the test (e.g. log export).
    """
    if timeout is None or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("A finite positive test subprocess timeout is required")
    args = list(args)
    if not args or Path(args.pop(0)).resolve() != Path(sys.executable).resolve():
        raise ValueError("Only the current Python interpreter may be launched")
    flags = []
    while args and args[0] in ("-O", "-OO", "-u", "-B"):
        flags.append(args.pop(0))
    if not args:
        raise ValueError("Missing test command")
    if args[0] in ("-c", "-m"):
        mode = {"-c": "code", "-m": "module"}[args.pop(0)]
    else:
        mode = "script"
    if not args:
        raise ValueError("Missing script, code or module")
    command = [sys.executable, *flags, str(ROOT / "tests/isolated_child.py"),
               "qt" if qt else "plain", mode, *args]
    def launch(directory):
        return subprocess.run(command, cwd=cwd or ROOT,
                              env=profile_environment(directory, env), timeout=timeout, **kwargs)
    if profile is not None:
        return launch(profile)
    with TemporaryDirectory(prefix="cmx-subprocess-", ignore_cleanup_errors=True) as directory:
        return launch(directory)
