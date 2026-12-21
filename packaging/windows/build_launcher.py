"""Compile the Windows launcher with resources derived from the application version."""
import ctypes
from ctypes import wintypes
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def components(version):
    if not isinstance(version, str) or not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version):
        raise ValueError("Expected major.minor.patch version")
    parts = tuple(map(int, version.split("."))) + (0,)
    if any(part > 65535 for part in parts):
        raise ValueError("Version exceeds Windows resource limits")
    return parts


def resource_header(version):
    parts = components(version)
    return (f"#define CMX_VERSION_COMPONENTS {','.join(map(str, parts))}\n"
            f'#define CMX_PRODUCT_VERSION "{version}"\n'
            f'#define CMX_FILE_VERSION "{version}.0"\n')


def pe_versions(path):
    """Read both fixed numeric and localized string PE version resources."""
    api = ctypes.WinDLL("version", use_last_error=True)
    size_fn = api.GetFileVersionInfoSizeW
    size_fn.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
    size_fn.restype = wintypes.DWORD
    info_fn = api.GetFileVersionInfoW
    info_fn.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID]
    info_fn.restype = wintypes.BOOL
    query = api.VerQueryValueW
    query.argtypes = [wintypes.LPCVOID, wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.UINT)]
    query.restype = wintypes.BOOL
    path = str(Path(path).resolve())
    size = size_fn(path, None)
    if not size:
        raise ValueError(f"No PE version resource: {path}")
    buffer = ctypes.create_string_buffer(size)
    if not info_fn(path, 0, size, buffer):
        raise ctypes.WinError(ctypes.get_last_error())
    def get(key):
        addr, length = ctypes.c_void_p(), wintypes.UINT()
        if not query(buffer, key, ctypes.byref(addr), ctypes.byref(length)) or not addr.value:
            raise ValueError(f"Missing PE version field {key}: {path}")
        return addr, length.value
    addr, length = get("\\")
    if length < 52:
        raise ValueError("Invalid fixed version structure")
    fixed = ctypes.cast(addr, ctypes.POINTER(wintypes.DWORD))
    if fixed[0] != 0xFEEF04BD:
        raise ValueError("Invalid fixed version signature")
    def unpack(ms, ls):
        return (ms >> 16, ms & 65535, ls >> 16, ls & 65535)
    addr, length = get(r"\VarFileInfo\Translation")
    if length < 4:
        raise ValueError("Missing version language/codepage")
    language, codepage = ctypes.cast(addr, ctypes.POINTER(wintypes.WORD))[:2]
    prefix = f"\\StringFileInfo\\{language:04x}{codepage:04x}\\"
    strings = {}
    for name in ("FileVersion", "ProductVersion"):
        addr, length = get(prefix + name)
        strings[name] = ctypes.wstring_at(addr, length).rstrip("\0")
    return unpack(fixed[2], fixed[3]), unpack(fixed[4], fixed[5]), strings


def check_pe_version(path, version):
    expected = components(version)
    file_fixed, product_fixed, strings = pe_versions(path)
    if (file_fixed, product_fixed, strings) != (expected, expected,
            {"FileVersion": version + ".0", "ProductVersion": version}):
        raise ValueError(f"PE version mismatch for {path}: {(file_fixed, product_fixed, strings)}")


def build_launcher(output, version, *, windres="windres", gcc="gcc"):
    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cmx-launcher-") as directory:
        tmp = Path(directory)
        (tmp / "launcher_version.h").write_text(resource_header(version), encoding="ascii")
        obj = tmp / "launcher.o"
        subprocess.run([windres, "-I", str(tmp), "-i", str(HERE / "launcher.rc"), "-o", str(obj)],
                       cwd=HERE, check=True, timeout=120)
        subprocess.run([gcc, "-municode", "-mwindows", "-O2", str(HERE / "launcher.c"), str(obj),
                        "-o", str(output)], cwd=HERE, check=True, timeout=120)
    check_pe_version(output, version)
    return output
