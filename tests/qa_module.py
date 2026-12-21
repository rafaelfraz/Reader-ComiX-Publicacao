"""Execute one unittest module, isolating both imports and each test."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from tests.isolation import process_profile


class IsolatedResult(unittest.TextTestResult):
    def startTest(self, test):
        super().startTest(test)
        self._test_profile = TemporaryDirectory(prefix="case-", ignore_cleanup_errors=True)
        self._test_context = process_profile(
            self._test_profile.name, restore_qt_to=Path(os.environ["CMX_TEST_PROFILE"]))
        self._test_context.__enter__()

    def stopTest(self, test):
        try:
            self._test_context.__exit__(None, None, None)
            self._test_profile.cleanup()
        finally:
            super().stopTest(test)


if __name__ == "__main__":
    if "CMX_TEST_PROFILE" not in os.environ:
        raise SystemExit("Use the isolated QA supervisor")
    suite = unittest.defaultTestLoader.loadTestsFromName(sys.argv[1])
    result = unittest.TextTestRunner(verbosity=2, resultclass=IsolatedResult).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
