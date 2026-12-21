"""Synthetic distribution audit fixtures, independent of the Windows installer."""
from pathlib import Path
import runpy

import pytest

audit = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/audit_distribution.py"))["audit"]


@pytest.fixture
def package(tmp_path):
    def put(name, content):
        f = tmp_path / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content, encoding="utf8")
    put("packaging/windows/requirements.lock", "demo-lib==1.0\n")
    put("native/cmx_sessions/Cargo.lock", '[[package]]\nname="crate"\nversion="1"\nsource="registry"\n')
    put("native-licenses/crate-1/LICENSE-MIT", "sample")
    put("runtime/packages/demo_lib-1.0.dist-info/METADATA", "Name: Demo_Lib\nVersion: 1.0\nLicense: MIT\n")
    put("runtime/packages/demo_lib-1.0.dist-info/licenses/LICENSE", "sample")
    for item in ("runtime/LICENSE.txt", "tools/7-Zip/License.txt", "tools/Tesseract-OCR/doc/LICENSE",
                 "tools/Tesseract-OCR/doc/tessdata-LICENSE", "AVISOS_DISTRIBUICAO.md"):
        put(item, "sample")
    return tmp_path


def test_matching_inventory(package):
    data = audit(package, package)
    assert data["review"] == []
    assert data["packages"]["demo-lib"]["version"] == "1.0"
    assert len(data["native_notices"]["crate-1"][0]["sha256"]) == 64
    assert data == audit(package, package)


def test_drift_and_missing_notices(package):
    (package / "packaging/windows/requirements.lock").write_text("demo-lib==2.0\n")
    (package / "native-licenses/crate-1/LICENSE-MIT").write_bytes(b"")
    (package / "tools/7-Zip/License.txt").unlink()
    issues = audit(package, package)["review"]
    assert len(issues) == 3
    assert any("lock=2.0, payload=1.0" in x for x in issues)


@pytest.mark.parametrize("name,notice,expected", [
    ("PyMuPDF", "COPYING", "One-line COPYING"),
    ("PySide6_Pdf", "LicenseRef-Qt-Commercial.txt", "Only commercial notice"),
])
def test_summary_is_flagged(package, name, notice, expected):
    info = package / "runtime/packages/demo_lib-1.0.dist-info"
    (info / "METADATA").write_text(f"Name: {name}\nVersion: 1.0\n")
    (info / "licenses/LICENSE").rename(info / "licenses" / notice)
    assert any(expected in s for s in audit(package, package)["review"])
