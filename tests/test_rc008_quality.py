"""RC-008 quality gate contracts; no network, real library, or nested suite."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from tests import run_ci_quality as ci

ROOT = Path(__file__).resolve().parents[1]


def junit(path, *, tests=2, skipped=0, failures=0, errors=0):
    path.write_text(
        f'<testsuites><testsuite tests="{tests}" skipped="{skipped}" '
        f'failures="{failures}" errors="{errors}"/></testsuites>', encoding="utf-8")


@pytest.mark.parametrize("counts,expected", [
    (dict(tests=3, skipped=1), True),
    (dict(tests=0), False),
    (dict(tests=2, skipped=2), False),
    (dict(tests=3, failures=1), False),
    (dict(tests=3, errors=1), False),
])
def test_junit_gate(tmp_path, counts, expected):
    path = tmp_path / "junit.xml"
    junit(path, **counts)
    assert ci.passing(ci.summarize_junit(path)) == expected


def test_junit_rejects_inconsistent_counts(tmp_path):
    path = tmp_path / "junit.xml"
    junit(path, tests=1, skipped=2)
    with pytest.raises(ValueError, match="Inconsistent"):
        ci.summarize_junit(path)


def test_report_refuses_previous_run(tmp_path):
    out = tmp_path / "quality"
    out.mkdir()
    with pytest.raises(FileExistsError):
        ci.run("python", out, 15)


@pytest.mark.parametrize("scenario,expected", [
    ("pass", 0), ("wrong_backend", 1), ("lint_failure", 1),
    ("pytest_failure", 1), ("missing_junit", 1), ("all_skipped", 1),
])
def test_run_records_fail_closed(tmp_path, scenario, expected):
    output = tmp_path / "quality"
    runtime = {"backend": "python" if scenario != "wrong_backend" else "python-fallback",
               "native_planner": False, "qt": "6.12.0", "qpa": "offscreen"}
    probe = SimpleNamespace(returncode=0, stdout=json.dumps(runtime), stderr="")
    version = ci.runpy.run_path(str(ROOT / "reader_comix/__version__.py"))["__version__"]

    def fake_run(command, **kwargs):
        if "--version" in command:
            return SimpleNamespace(returncode=0, stdout=version + "\n")
        if "-m" in command:
            return SimpleNamespace(returncode=1 if scenario == "lint_failure" else 0)
        if scenario != "missing_junit":
            junit(output / "junit.xml", skipped=2 if scenario == "all_skipped" else 0)
        return SimpleNamespace(returncode=1 if scenario == "pytest_failure" else 0)

    # GITHUB_STEP_SUMMARY is the real runner output; isolate unit test fixtures.
    with patch.object(ci, "run_python", return_value=probe), patch.object(ci, "execute", side_effect=fake_run), patch.dict(ci.os.environ, {"GITHUB_STEP_SUMMARY": ""}):
        assert ci.run("python", output, 15) == expected
    report = json.loads((output / "report.json").read_text("utf-8"))
    assert report["requested_backend"] == "python"
    assert report["status"] == ("passed" if expected == 0 else "failed")
    assert (output / "summary.md").is_file()


def test_workflow_requires_both_backends_and_never_releases():
    workflow = (ROOT / ".github/workflows/quality.yml").read_text("utf-8")
    assert "backend: [python, rust]" in workflow
    assert "fail-fast: false" in workflow
    assert "needs: quality" in workflow
    assert 'if [ "$MATRIX_RESULT" != "success" ]' in workflow
    assert "run_ci_quality.py" in workflow
    assert "contents: read" in workflow
    assert "contents: write" not in workflow
    assert "gh release" not in workflow
    assert "persist-credentials: false" in workflow
    assert "pull_request:" in workflow
    assert "timeout-minutes: 45" in workflow
    assert "name: quality-${{ matrix.backend }}" in workflow
    # :all: followed by a space is invalid inside an unquoted YAML plain scalar.
    assert "run: python -m pip install --only-binary=:all:" not in workflow
    assert "run: |\n          python -m pip install --only-binary=:all:" in workflow
