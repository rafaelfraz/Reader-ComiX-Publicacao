"""Regression tests for portable fonts and non-optional bundle checks."""
import os
from pathlib import Path
import sys
import unittest

from reader_comix.reading.font_resolution import resolve_font
from tests.isolation import run_python

ROOT = Path(__file__).resolve().parents[1]


class FontFallbackTests(unittest.TestCase):
    def test_preferred_font_and_installed_alternatives(self):
        self.assertEqual(resolve_font('Arial', ['ARIAL', 'Segoe UI'], fallback=True), 'ARIAL')
        self.assertEqual(resolve_font('Arial', ['Segoe UI', 'Liberation Sans'], fallback=True), 'Liberation Sans')

    def test_empty_database_has_stable_generic_fallback(self):
        self.assertEqual(resolve_font('Arial', [], fallback=True), 'sans-serif')
        self.assertEqual(resolve_font('Times New Roman', [], fallback=True), 'serif')
        self.assertIsNone(resolve_font('Arial', []))
        self.assertIsNone(resolve_font('unsupported', [], fallback=True))


class BundleChecksTests(unittest.TestCase):
    def test_backend_checks_are_enabled_even_with_optimization(self):
        probe = """
from unittest.mock import patch
from reader_comix import release_checks
from reader_comix.reading import document_session, page_queue
import sys
case = sys.argv[1]
with patch.object(release_checks.importlib, 'import_module'), patch.object(document_session, 'create', return_value=(object(), 'python' if case == 'session' else 'rust')), patch.object(page_queue, 'planner', return_value=page_queue.python_next):
    try:
        release_checks.verify_bundle()
    except RuntimeError as exc:
        print(str(exc))
    else:
        raise SystemExit('validation unexpectedly succeeded')
"""
        for flags in ([], ['-O']):
            for case, expected in [('session', 'Rust session extension missing'),
                                   ('planner', 'Rust page planner missing')]:
                with self.subTest(flags=flags, case=case):
                    result = run_python([sys.executable, *flags, '-c', probe, case], cwd=ROOT,
                                            env={**os.environ, 'PYTHONPATH': str(ROOT)},
                                            capture_output=True, text=True, timeout=15)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout.strip(), expected)
