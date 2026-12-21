"""Isolate collection and every test, including Qt preferences."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from tests.isolation import process_profile

_profile = None
_context = None
_original_backend = None


def pytest_configure(config):
    global _profile, _context, _original_backend
    _original_backend = os.environ.get("CMX_SESSION_BACKEND")
    backend = _original_backend or "python"
    if backend not in ("python", "rust"):
        raise pytest.UsageError("CMX_SESSION_BACKEND must be python or rust")
    os.environ["CMX_SESSION_BACKEND"] = backend
    _profile = TemporaryDirectory(prefix="cmx-tests-", ignore_cleanup_errors=True)
    _context = process_profile(_profile.name)
    _context.__enter__()


def pytest_sessionstart(session):
    # Fail closed if a requested native backend silently falls back to Python.
    from reader_comix.reading.document_session import create
    from reader_comix.reading.page_queue import planner, python_next

    requested = os.environ["CMX_SESSION_BACKEND"]
    actual = create()[1]
    native_planner = planner() is not python_next
    if actual != requested or native_planner != (requested == "rust"):
        raise pytest.UsageError(
            f"Backend requested={requested}, actual={actual}, native_planner={native_planner}"
        )


def pytest_report_header(config):
    return f"Reader Comix backend: {os.environ.get('CMX_SESSION_BACKEND')} (explicit)"


@pytest.fixture(autouse=True)
def _isolated_test_profile(tmp_path):
    with process_profile(tmp_path / "profile", restore_qt_to=Path(_profile.name)):
        yield


def pytest_unconfigure(config):
    if _context is not None:
        _context.__exit__(None, None, None)
    if _profile is not None:
        _profile.cleanup()
    if _original_backend is None:
        os.environ.pop('CMX_SESSION_BACKEND', None)
    else:
        os.environ['CMX_SESSION_BACKEND'] = _original_backend
