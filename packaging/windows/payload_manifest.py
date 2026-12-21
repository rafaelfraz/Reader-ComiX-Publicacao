"""Deterministic payload inventory and verification (not a digital signature)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat

MANIFEST = "payload-manifest.json"
UNINSTALLER = "Desinstalar.exe"


def _metadata(version, commit):
    if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", version, re.ASCII):
        raise ValueError("Invalid version")
    if commit is not None and (not isinstance(commit, str) or not re.fullmatch(r"[0-9a-fA-F]{40}", commit)):
        raise ValueError("Invalid source commit")


def _safe_path(name):
    if not isinstance(name, str) or not name:
        raise ValueError("Invalid manifest path")
    for part in name.split("/"):
        if (not part or part in (".", "..") or part.endswith((" ", ".")) or
                re.search(r'[\x00-\x1f<>:"\\|?*]', part) or
                re.fullmatch(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?", part, re.I)):
            raise ValueError(f"Invalid manifest path: {name!r}")
    return name


def _check_node(path, directory=False):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
        raise ValueError(f"Link/reparse point not allowed: {path}")
    if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
        raise ValueError(f"Unexpected filesystem object: {path}")
    return info


def _files(root, *, ignore_caches=False):
    root = Path(root)
    _check_node(root, directory=True)
    seen = set()
    def on_error(exc):
        raise exc
    for folder, dirs, files in os.walk(root, topdown=True, onerror=on_error, followlinks=False):
        base = Path(folder)
        if ignore_caches:
            dirs[:] = [name for name in dirs if name != "__pycache__"]
            files = [name for name in files if not name.endswith(".pyc")]
        for name in sorted(dirs):
            path = base / name
            _check_node(path, directory=True)
            relative = _safe_path(path.relative_to(root).as_posix())
            if relative.casefold() in seen:
                raise ValueError(f"Case-insensitive duplicate: {relative}")
            seen.add(relative.casefold())
        for name in sorted(files):
            path = base / name
            _check_node(path)
            relative = _safe_path(path.relative_to(root).as_posix())
            if relative.casefold() in seen:
                raise ValueError(f"Case-insensitive duplicate: {relative}")
            seen.add(relative.casefold())
            yield relative, path


def _entry(name, path):
    size = _check_node(path).st_size
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if path.stat().st_size != size:
        raise ValueError(f"File changed during verification: {name}")
    return {"path": name, "bytes": size, "sha256": digest}


def _inventory(payload, *, installed=False):
    entries = {}
    for name, path in _files(payload):
        if name == MANIFEST or (installed and name == UNINSTALLER):
            continue
        if name.casefold() in (MANIFEST.casefold(), UNINSTALLER.casefold()):
            raise ValueError(f"Reserved payload file: {name}")
        entries[name] = _entry(name, path)
    return entries


def write_payload_manifest(payload, version, source_commit=None):
    payload = Path(payload)
    _metadata(version, source_commit)
    entries = _inventory(payload)
    manifest = payload / MANIFEST
    data = {"schema": 1, "version": version, "source_commit": source_commit,
            "files": [entries[name] for name in sorted(entries)]}
    manifest.write_bytes((json.dumps(data, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return manifest


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def _load_manifest(raw):
    data = json.loads(raw, object_pairs_hook=_unique_object)
    if (not isinstance(data, dict) or set(data) != {"schema", "version", "source_commit", "files"}
            or type(data["schema"]) is not int or data["schema"] != 1 or not isinstance(data["files"], list)):
        raise ValueError("Invalid manifest schema")
    _metadata(data["version"], data["source_commit"])
    entries = {}
    seen = set()
    for entry in data["files"]:
        if not isinstance(entry, dict) or set(entry) != {"path", "bytes", "sha256"}:
            raise ValueError("Invalid manifest entry")
        name = _safe_path(entry["path"])
        folded = name.casefold()
        if folded in seen or folded in (MANIFEST.casefold(), UNINSTALLER.casefold()):
            raise ValueError(f"Duplicate/reserved manifest path: {name}")
        if (type(entry["bytes"]) is not int or entry["bytes"] < 0 or
                not isinstance(entry["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])):
            raise ValueError(f"Invalid size/hash: {name}")
        entries[name] = entry
        seen.add(folded)
    return data, entries


def _compare(expected, actual):
    missing = sorted(expected.keys() - actual.keys())
    extra = sorted(actual.keys() - expected.keys())
    changed = sorted(name for name in expected.keys() & actual.keys() if expected[name] != actual[name])
    if missing or extra or changed:
        raise ValueError(f"Payload mismatch: missing={missing[:12]}, extra={extra[:12]}, changed={changed[:12]}")


def verify_payload(payload, *, reference=None, expected_version=None, expected_commit=None, installed=False):
    payload = Path(payload)
    _check_node(payload, directory=True)
    manifest = payload / MANIFEST
    _check_node(manifest)
    raw = manifest.read_bytes()
    if installed and reference is None:
        raise ValueError("Installed verification requires an external manifest")
    if reference is not None:
        reference = Path(reference)
        _check_node(reference)
        if reference.resolve().is_relative_to(payload.resolve()):
            raise ValueError("Reference must be external to the payload manifest")
        if reference.read_bytes() != raw:
            raise ValueError("External manifest differs from payload manifest")
    data, expected = _load_manifest(raw)
    if expected_version is not None and data["version"] != expected_version:
        raise ValueError("Version mismatch")
    if expected_commit is not None and data["source_commit"] != expected_commit:
        raise ValueError("Source commit mismatch")
    _compare(expected, _inventory(payload, installed=installed))
    return data


def verify_sources(payload, source_root):
    """Compare shipped application files byte-for-byte against the build checkout."""
    payload, source_root = Path(payload), Path(source_root)
    expected, actual = {}, {}
    for root, target in ((source_root, expected), (payload, actual)):
        for name, path in _files(root / "reader_comix", ignore_caches=(root == source_root)):
            relative = "reader_comix/" + name
            target[relative] = _entry(relative, path)
    for name, origin in (("main.py", "main.py"),
                         ("AVISOS_DISTRIBUICAO.md", "packaging/AVISOS_DISTRIBUICAO.md")):
        expected[name] = _entry(name, source_root / origin)
        actual[name] = _entry(name, payload / name)
    _compare(expected, actual)
    return len(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("--payload", required=True, type=Path)
    verify.add_argument("--reference", required=True, type=Path)
    verify.add_argument("--version", required=True)
    verify.add_argument("--source-commit")
    verify.add_argument("--source-root", type=Path)
    verify.add_argument("--installed", action="store_true")
    args = parser.parse_args()
    try:
        data = verify_payload(args.payload, reference=args.reference, expected_version=args.version,
                              expected_commit=args.source_commit, installed=args.installed)
        sources = verify_sources(args.payload, args.source_root) if args.source_root else None
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Verification failed: {exc}\n")
    print(f"Verified {len(data['files'])} files; version={data['version']}; commit={data['source_commit']}; sources={sources}")


if __name__ == "__main__":
    main()
