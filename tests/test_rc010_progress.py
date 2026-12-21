"""A real Reader restart preserves progress and annotations, without touching user data."""
import os
from pathlib import Path
import shutil
import sys

import pytest

from tests.isolation import run_python

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ("PDF_misto_PR2_passo3B.pdf", "EPUB_multilingue_teste.epub",
           "CBZ_drive_remoto_PR2_4.cbz")


@pytest.mark.parametrize("sample", SAMPLES)
def test_progress_survives_restart(tmp_path, sample):
    document = tmp_path / sample
    shutil.copyfile(ROOT / "samples" / sample, document)
    database = tmp_path / "library.sqlite3"
    state = tmp_path / "expected.json"
    for phase in ("write", "read"):
        result = run_python([sys.executable, str(ROOT / "tests/rc010_progress_probe.py"),
                             str(ROOT), phase, str(document), str(database), str(state)],
                            qt=True, profile=tmp_path / "restart-profile", timeout=60,
                            env=dict(os.environ), capture_output=True, text=True, encoding="utf-8",
                            errors="replace")
        assert result.returncode == 0, f"{phase}: {result.stdout}\n{result.stderr}"
