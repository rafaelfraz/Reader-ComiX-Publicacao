"""RC-009 offline inventory. Reads a verified payload without importing its code."""
import argparse
from email.parser import BytesHeaderParser
import hashlib
import json
from pathlib import Path
import re
import runpy
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def canonical(name):
    return re.sub("[-_.]+", "-", name).lower()


def evidence(root, file):
    raw = file.read_bytes()
    return {"path": file.relative_to(root).as_posix(), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}


def notices(root, folder):
    return [evidence(root, p) for p in sorted(folder.rglob("*"))
            if p.is_file() and re.match(r"^(licen[cs]e|copying|notice|copyright)", p.name, re.I)]


def audit(root, source=ROOT):
    lock = (source / "packaging/windows/requirements.lock").read_text("utf8")
    expected = {}
    for name, version in re.findall(r"^([A-Za-z0-9_.-]+)==([^\s]+)", lock, re.M):
        if canonical(name) in expected:
            raise ValueError("Duplicate requirement: " + name)
        expected[canonical(name)] = version
    if not expected:
        raise ValueError("Empty requirements lock")
    packages = {}
    issues = []
    for d in sorted((root / "runtime/packages").glob("*.dist-info")):
        metadata = BytesHeaderParser().parsebytes((d / "METADATA").read_bytes())
        name, version = metadata["Name"], metadata["Version"]
        if not name or not version or canonical(name) in packages:
            raise ValueError("Invalid or duplicate metadata: " + d.name)
        key = canonical(name)
        files = notices(root, d)
        declaration = metadata["License-Expression"] or metadata["License"]
        classifiers = [c for c in metadata.get_all("Classifier", []) if c.startswith("License ::")]
        packages[key] = {"name": name, "version": version, "license": declaration,
                         "classifiers": classifiers, "notices": files}
        if not any(f["bytes"] for f in files):
            issues.append("Missing notice: " + name)
        elif all(f["path"].endswith("LicenseRef-Qt-Commercial.txt") for f in files):
            issues.append("Only commercial notice in dist-info: " + name)
        if key == "pymupdf" and any(f["path"].endswith("/COPYING") and
                len((root / f["path"]).read_bytes().splitlines()) == 1 for f in files):
            issues.append("One-line COPYING: " + name)
    actual = {k: v["version"] for k, v in packages.items()}
    for k in sorted(set(expected) | set(actual)):
        if expected.get(k) != actual.get(k):
            issues.append(f"Python {k}: lock={expected.get(k)}, payload={actual.get(k)}")
    cargo = tomllib.loads((source / "native/cmx_sessions/Cargo.lock").read_text("utf8"))
    crates = {p["name"] + "-" + p["version"] for p in cargo["package"] if "source" in p}
    native = {d.name: notices(root, d) for d in sorted((root / "native-licenses").iterdir()) if d.is_dir()}
    for k in sorted(crates | native.keys()):
        if k not in crates or not any(f["bytes"] for f in native.get(k, [])):
            issues.append("Unmatched or missing Rust notice: " + k)
    required = ["runtime/LICENSE.txt", "tools/7-Zip/License.txt", "tools/Tesseract-OCR/doc/LICENSE",
                "tools/Tesseract-OCR/doc/tessdata-LICENSE", "AVISOS_DISTRIBUICAO.md"]
    auxiliary = []
    for name in required:
        path = root / name
        if not path.is_file() or not path.stat().st_size:
            issues.append("Missing: " + name)
        else:
            auxiliary.append(evidence(root, path))
    binaries = [evidence(root, f) for f in sorted(root.rglob("*"))
                if f.is_file() and f.suffix.lower() in {".dll", ".pyd", ".exe", ".traineddata"}
                and f.relative_to(root).as_posix() != "Desinstalar.exe"]
    return {"python_lock": expected, "packages": packages, "rust_lock": sorted(crates),
            "native_notices": native, "auxiliary_notices": auxiliary, "binaries_and_models": binaries,
            "review": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payload", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--installed", action="store_true")
    parser.add_argument("--source-commit")
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(args.payload.resolve()):
        parser.error("Save the report outside the payload")
    verifier = runpy.run_path(str(ROOT / "packaging/windows/payload_manifest.py"))
    version = runpy.run_path(str(ROOT / "reader_comix/__version__.py"))["__version__"]
    data = verifier["verify_payload"](args.payload, reference=args.reference, expected_version=version,
                                      expected_commit=args.source_commit, installed=args.installed)
    report = audit(args.payload)
    report.update(version=data["version"], source_commit=data["source_commit"],
                  manifest_sha256=hashlib.sha256(args.reference.read_bytes()).hexdigest(),
                  payload_files=len(data["files"]))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes((json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode())
    print("Python:", len(report["packages"]), "Rust:", len(report["native_notices"]),
          "binaries/models:", len(report["binaries_and_models"]))
    for issue in report["review"]:
        print(issue)


if __name__ == "__main__":
    main()
