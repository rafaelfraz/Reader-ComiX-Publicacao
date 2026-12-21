"""Contracts that explicitly exercise the pytest migration and its plugins."""
import os
from pathlib import Path
import sys

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QPushButton

from reader_comix.reading.document_session import create
from reader_comix.reading.page_queue import planner, python_next
from tests.isolation import run_python


@pytest.mark.parametrize("marker", ["first", "second"])
def test_per_case_qsettings_and_qtbot(tmp_path, qtbot, marker):
    profile = Path(os.environ["CMX_TEST_PROFILE"]).resolve()
    assert profile == (tmp_path / "profile").resolve()
    settings = QSettings("CMX", "RC005-runner")
    assert settings.format() == QSettings.Format.IniFormat
    assert Path(settings.fileName()).resolve().is_relative_to(profile)
    assert settings.value("marker") is None
    settings.setValue("marker", marker)
    settings.sync()
    assert settings.value("marker") == marker
    button = QPushButton("QA")
    qtbot.addWidget(button)
    button.show()
    with qtbot.waitSignal(button.clicked, timeout=1000):
        qtbot.mouseClick(button, Qt.MouseButton.LeftButton)


def test_backend_and_plugins(pytestconfig, record_testsuite_property):
    requested = os.environ["CMX_SESSION_BACKEND"]
    actual = create()[1]
    assert requested in ("python", "rust")
    assert requested == actual
    assert (planner() is not python_next) == (requested == "rust")
    assert pytestconfig.pluginmanager.hasplugin("pytest-qt")
    assert pytestconfig.pluginmanager.hasplugin("timeout")
    assert float(pytestconfig.getini("timeout")) == 120
    record_testsuite_property("CMX_SESSION_BACKEND", actual)


def test_timeout_plugin_actually_interrupts(tmp_path):
    # A synthetic hanging test stays outside the Reader suite and cannot
    # mutate any application data. Its subprocess should exit, not pass.
    probe = tmp_path / "test_timeout_probe.py"
    probe.write_text("import time\ndef test_hang():\n    time.sleep(30)\n", encoding="utf-8")
    config = tmp_path / "pytest.ini"
    config.write_text("[pytest]\n", encoding="utf-8")
    result = run_python(
        [sys.executable, "-m", "pytest", "-c", str(config), "-q",
         "--timeout=0.5", "--timeout-method=thread", str(probe)],
        qt=True, capture_output=True, text=True, timeout=20)
    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert "Timeout" in output and "test_hang" in output, output
