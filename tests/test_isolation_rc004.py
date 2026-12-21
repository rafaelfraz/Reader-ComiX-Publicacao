"""Regression tests for test process and profile isolation."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests.isolation import run_python


class IsolationTests(unittest.TestCase):
    def test_two_profiles_do_not_share_disk_or_qsettings(self):
        script = """
import json, os
from pathlib import Path
from PySide6.QtCore import QSettings
profile = Path(os.environ["CMX_TEST_PROFILE"])
settings = QSettings("CMX", "RC004-isolation")
file = Path(settings.fileName()).resolve()
assert settings.format() == QSettings.Format.IniFormat
assert file.is_relative_to(profile)
assert Path(QSettings(QSettings.Scope.SystemScope, "CMX", "RC004-isolation").fileName()).is_relative_to(profile)
try:
    QSettings(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, "CMX", "RC004-isolation")
except ValueError:
    pass
else:
    raise AssertionError("native settings allowed")
before = settings.value("marker")
settings.setValue("marker", "child")
settings.sync()
path = Path(os.environ["LOCALAPPDATA"]) / "marker.txt"
exists = path.exists()
path.write_text("test")
print(json.dumps({"before": before, "exists": exists,
                  "profile": str(profile), "settings": str(file),
                  "home": str(Path.home())}))
"""
        parent = dict(os.environ)
        first = run_python([sys.executable, "-c", script], qt=True,
                           capture_output=True, text=True, check=True)
        second = run_python([sys.executable, "-c", script], qt=True,
                            capture_output=True, text=True, check=True)
        a, b = json.loads(first.stdout), json.loads(second.stdout)
        self.assertIsNone(a["before"])
        self.assertIsNone(b["before"])
        self.assertFalse(a["exists"] or b["exists"])
        self.assertNotEqual(a["profile"], b["profile"])
        self.assertTrue(Path(a["home"]).is_relative_to(a["profile"]))
        self.assertTrue(Path(b["home"]).is_relative_to(b["profile"]))
        self.assertFalse(Path(a["profile"]).exists())
        self.assertFalse(Path(b["profile"]).exists())
        self.assertEqual(dict(os.environ), parent)

    def test_parent_can_share_explicit_fixture_profile(self):
        script = """
from pathlib import Path
import os
p = Path(os.environ["LOCALAPPDATA"]) / "cache.txt"
print(p.read_text() if p.exists() else "empty")
p.write_text("cached")
"""
        with tempfile.TemporaryDirectory() as profile:
            first = run_python([sys.executable, "-c", script], profile=profile,
                               check=True, capture_output=True, text=True)
            second = run_python([sys.executable, "-c", script], profile=profile,
                                check=True, capture_output=True, text=True)
            self.assertEqual(first.stdout.strip(), "empty")
            self.assertEqual(second.stdout.strip(), "cached")

    def test_timeout_and_fake_qt_import(self):
        probe = "import sys; assert 'PySide6' not in sys.modules; print('no Qt loaded')"
        result = run_python([sys.executable, "-c", probe], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.strip(), "no Qt loaded")
        with self.assertRaises(subprocess.TimeoutExpired):
            run_python([sys.executable, "-c", "import time; time.sleep(10)"], timeout=0.5,
                       capture_output=True, text=True)
        with self.assertRaises(ValueError):
            run_python([sys.executable, "-c", "pass"], timeout=None)

    def test_imports_with_isolated_interpreter(self):
        result = run_python([sys.executable, "-c", "import reader_comix; print('ok')"],
                            capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.strip(), "ok")
