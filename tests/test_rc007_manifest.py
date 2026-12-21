"""RC-007: fail-closed verification and generated PE metadata."""
import json
from pathlib import Path
import runpy
import shutil
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
VERSION = runpy.run_path(str(ROOT / "reader_comix/__version__.py"))["__version__"]
manifest_module = runpy.run_path(str(ROOT / "packaging/windows/payload_manifest.py"))
write_manifest = manifest_module["write_payload_manifest"]
verify = manifest_module["verify_payload"]
verify_sources = manifest_module["verify_sources"]
launcher = runpy.run_path(str(ROOT / "packaging/windows/build_launcher.py"))
SHA = "a" * 40


@pytest.fixture
def payload(tmp_path):
    root = tmp_path / "payload"
    root.mkdir()
    (root / "a.txt").write_bytes(b"abc")
    (root / "nested").mkdir()
    (root / "nested" / "b.bin").write_bytes(bytes(range(10)))
    return root


def test_manifest_deterministic(payload, tmp_path):
    first = write_manifest(payload, VERSION, SHA)
    original = first.read_bytes()
    assert write_manifest(payload, VERSION, SHA).read_bytes() == original
    reference = tmp_path / "reference.json"
    shutil.copyfile(first, reference)
    data = verify(payload, reference=reference, expected_version=VERSION, expected_commit=SHA, installed=True)
    assert [f["path"] for f in data["files"]] == ["a.txt", "nested/b.bin"]
    assert len(data["files"]) == 2


@pytest.mark.parametrize("defect", ["changed", "missing", "extra", "case", "uninstaller"])
def test_manifest_rejects_payload_defects(payload, defect):
    write_manifest(payload, VERSION, SHA)
    if defect == "changed":
        (payload / "a.txt").write_bytes(b"xyz")
    elif defect == "missing":
        (payload / "a.txt").unlink()
    elif defect == "extra":
        (payload / "surprise.txt").write_bytes(b"x")
    elif defect == "case":
        (payload / "a.txt").rename(payload / "temporary.txt")
        (payload / "temporary.txt").rename(payload / "A.txt")
    else:
        (payload / "Desinstalar.exe").write_bytes(b"x")
    with pytest.raises(ValueError):
        verify(payload)


def test_external_reference_and_uninstaller(payload, tmp_path):
    manifest = write_manifest(payload, VERSION, SHA)
    reference = tmp_path / "reference.json"
    shutil.copyfile(manifest, reference)
    (payload / "Desinstalar.exe").write_bytes(b"synthetic installer output")
    assert verify(payload, reference=reference, installed=True)["version"] == VERSION
    with pytest.raises(ValueError, match="external"):
        verify(payload, installed=True)
    with pytest.raises(ValueError, match="external"):
        verify(payload, reference=manifest, installed=True)
    data = json.loads(manifest.read_bytes())
    data["version"] = "9.9.9"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="differs"):
        verify(payload, reference=reference, installed=True)


@pytest.mark.parametrize("name", ["../escape", "/absolute", "C:/absolute", "nested/../escape",
                                 "nested\\b.bin", "NUL.txt", "a.txt", "A.TXT",
                                 "nested//b.bin", "payload-manifest.json", "Desinstalar.exe"])
def test_rejects_malformed_or_duplicate_manifest_paths(payload, name):
    manifest = write_manifest(payload, VERSION, SHA)
    data = json.loads(manifest.read_bytes())
    data["files"].append(dict(data["files"][0], path=name))
    manifest.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        verify(payload)


@pytest.mark.parametrize("field,value", [("bytes", True), ("bytes", -1), ("sha256", "short")])
def test_invalid_entry_metadata(payload, field, value):
    manifest = write_manifest(payload, VERSION, SHA)
    data = json.loads(manifest.read_bytes())
    data["files"][0][field] = value
    manifest.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        verify(payload)


def test_version_and_commit_mismatch(payload):
    write_manifest(payload, VERSION, SHA)
    with pytest.raises(ValueError, match="Version mismatch"):
        verify(payload, expected_version="9.9.9")
    with pytest.raises(ValueError, match="commit mismatch"):
        verify(payload, expected_commit="b" * 40)
    with pytest.raises(ValueError):
        write_manifest(payload, VERSION, "not-a-sha")


def test_exact_shipped_sources(tmp_path):
    source, installed = tmp_path / "source", tmp_path / "payload"
    for root in (source, installed):
        (root / "reader_comix").mkdir(parents=True)
        (root / "reader_comix" / "core.py").write_bytes(b"x=1\r\n")
        (root / "main.py").write_bytes(b"entry")
    (source / "packaging").mkdir()
    (source / "packaging" / "AVISOS_DISTRIBUICAO.md").write_bytes(b"notice")
    (installed / "AVISOS_DISTRIBUICAO.md").write_bytes(b"notice")
    (source / "reader_comix" / "__pycache__").mkdir()
    (source / "reader_comix" / "__pycache__" / "core.pyc").write_bytes(b"cache")
    assert verify_sources(installed, source) == 3
    (installed / "reader_comix" / "core.py").write_bytes(b"x=1\n")
    with pytest.raises(ValueError, match="changed"):
        verify_sources(installed, source)


def test_generated_resource_has_no_hardcoded_product_version():
    header = launcher["resource_header"]("3.42.7")
    assert "CMX_VERSION_COMPONENTS 3,42,7,0" in header
    assert 'CMX_PRODUCT_VERSION "3.42.7"' in header
    assert 'CMX_FILE_VERSION "3.42.7.0"' in header
    rc = (ROOT / "packaging/windows/launcher.rc").read_text("utf-8")
    assert "FILEVERSION CMX_VERSION_COMPONENTS" in rc
    assert "PRODUCTVERSION CMX_VERSION_COMPONENTS" in rc
    assert '"ProductVersion", CMX_PRODUCT_VERSION' in rc
    assert '"FileVersion", CMX_FILE_VERSION' in rc
    home = (ROOT / "reader_comix/ui/home.py").read_text("utf-8")
    assert "from ..__version__ import __version__" in home
    assert "Reader Comix {__version__}" in home
    assert "Reader Comix 2.1.1" not in home


@pytest.mark.parametrize("invalid", ["2.1.1-rc1", "2.1", "2.01.1", "65536.1.1", '2.1.1"'])
def test_invalid_pe_versions(invalid):
    with pytest.raises(ValueError):
        launcher["resource_header"](invalid)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PE resources")
def test_obsolete_vendored_launcher_rejected():
    old = ROOT / "packaging/windows/ReaderComiX.exe"
    # This is the historically vendored binary, no longer used by stage.py.
    assert launcher["pe_versions"](old)[2]["ProductVersion"] == "2.0.0-rc1"
    with pytest.raises(ValueError, match="PE version mismatch"):
        launcher["check_pe_version"](old, VERSION)


def test_launcher_build_is_mandatory_and_cannot_use_vendored_binary():
    stage = (ROOT / "packaging/windows/stage.py").read_text("utf-8")
    assert "launcher = build_launcher(" in stage
    assert "prepare(payload, cache, args.archiver, launcher)" in stage
    assert "check_pe_version(payload / 'ReaderComiX.exe', version)" in stage
    assert "verify_sources(payload, ROOT)" in stage
    assert "check_pe_version(build / name, version)" in stage
