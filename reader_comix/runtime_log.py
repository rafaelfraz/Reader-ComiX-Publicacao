"""Local, bounded operational diagnostics without document or credential data."""
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import platform
import sys
from zipfile import ZipFile, ZIP_DEFLATED

from .__version__ import __version__

LOGGER = logging.getLogger("reader_comix.runtime")


def log_directory():
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "CMX" / "logs"


def configure_logging():
    if LOGGER.handlers:
        return
    try:
        folder = log_directory()
        folder.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(folder / "reader.log", maxBytes=512_000,
                                      backupCount=2, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        LOGGER.addHandler(handler)
        LOGGER.setLevel(logging.INFO)
        LOGGER.propagate = False
        LOGGER.info("APP_START version=%s", __version__)
    except OSError:
        # Diagnostics must not prevent launching the reader.
        LOGGER.addHandler(logging.NullHandler())


def report_error(code, error):
    """Log a stable code and exception type, not a potentially sensitive message."""
    configure_logging()
    LOGGER.error("%s exception=%s", code, type(error).__name__)


def export_diagnostics(output):
    """Export a local zip containing only our bounded operational log and metadata."""
    output = Path(output)
    metadata = {
        "version": __version__, "python": platform.python_version(),
        "platform": platform.system(), "platform_release": platform.release(),
        "architecture": platform.machine(), "backend_requested": os.getenv("CMX_SESSION_BACKEND", "python"),
    }
    folder = log_directory()
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
        archive.writestr("environment.json", json.dumps(metadata, indent=2))
        for name in ("reader.log", "reader.log.1", "reader.log.2"):
            path = folder / name
            if path.is_file():
                archive.write(path, name)
    return output
