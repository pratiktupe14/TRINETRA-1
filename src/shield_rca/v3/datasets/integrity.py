"""Streaming, memory-efficient dataset integrity verification (Phase 9.0B).

Never extracts archives permanently and never executes archive contents.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import time
import zipfile
from pathlib import Path
from typing import Callable

from shield_rca.v3.core.paths import is_reparse_or_symlink

SUPPORTED_EXTENSIONS = frozenset(
    {".csv", ".json", ".jsonld", ".xml", ".yaml", ".yml", ".txt", ".log", ".zip", ".gz", ".rar", ".parquet", ".owl", ".ttl", ".binetflow", ".pcap"}
)

BUF_BYTES = 4 * 1024 * 1024


def compute_sha256_streaming(
    path: Path,
    *,
    cancel_check: Callable[[], bool] | None = None,
) -> tuple[str, int, bool]:
    """Return `(sha256_hex, size_bytes, html_error_page)`. Raises InterruptedError if cancelled."""
    h = hashlib.sha256()
    total = 0
    first_chunk = b""
    with open(path, "rb") as f:
        while True:
            if cancel_check and cancel_check():
                raise InterruptedError("Checksum verification cancelled.")
            chunk = f.read(BUF_BYTES)
            if not chunk:
                break
            if not first_chunk:
                first_chunk = chunk[:512]
            h.update(chunk)
            total += len(chunk)
    ext = path.suffix.lower()
    head_low = first_chunk.lstrip().lower()
    html_err = ext not in {".html", ".htm", ".xml", ".owl", ".svg"} and head_low.startswith(
        (b"<!doctype html", b"<html")
    )
    return h.hexdigest(), total, html_err


def sniff_archive_integrity(path: Path) -> str:
    """Safely check archive metadata/CRC without extracting to disk."""
    name_low = path.name.lower()
    if name_low.endswith(".crdownload") or name_low.endswith(".part"):
        return "UNCONFIRMED_DOWNLOAD"
    ext = path.suffix.lower()
    if ext == ".zip":
        try:
            with zipfile.ZipFile(path, "r") as z:
                _ = len(z.namelist())
                return "HEADER_OK"
        except zipfile.BadZipFile:
            return "CORRUPTED"
        except Exception:
            return "ERROR"
    if ext in {".rar", ".gz"}:
        seven = shutil.which("7z") or (r"C:\Program Files\7-Zip\7z.exe" if Path(r"C:\Program Files\7-Zip\7z.exe").exists() else None)
        if not seven:
            return "UNVERIFIED_TOOL_MISSING"
        try:
            r = subprocess.run([seven, "l", "-slt", str(path)], capture_output=True, text=True, timeout=15)
            return "HEADER_OK" if r.returncode == 0 else "CORRUPTED"
        except Exception:
            return "PARTIALLY_VERIFIED"
    return "NOT_ARCHIVE"


def verify_single_file(
    path: Path,
    relative_path: str,
    *,
    expected_sha256: str | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> dict:
    """Run safe streaming verification against a single dataset file."""
    checked_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if is_reparse_or_symlink(path):
        return {
            "relative_path": relative_path,
            "size_bytes": None,
            "sha256": None,
            "expected_sha256": expected_sha256,
            "checksum_match": None,
            "archive_crc_status": "REFUSED_SYMLINK",
            "html_error_page": False,
            "empty_file": False,
            "status": "QUARANTINED",
            "checked_at": checked_at,
        }
    sha, size, html_err = compute_sha256_streaming(path, cancel_check=cancel_check)
    empty = size == 0
    crc = sniff_archive_integrity(path)
    match = (sha == expected_sha256) if expected_sha256 else None
    if crc == "UNCONFIRMED_DOWNLOAD":
        status = "UNCONFIRMED_DOWNLOAD"
    elif empty or crc == "CORRUPTED" or (match is False):
        status = "CORRUPTED" if crc == "CORRUPTED" or empty else "STALE_MANIFEST"
    elif html_err:
        status = "QUARANTINED"
    elif match is True:
        status = "VERIFIED"
    else:
        status = "PARTIALLY_VERIFIED"
    return {
        "relative_path": relative_path,
        "size_bytes": size,
        "sha256": sha,
        "expected_sha256": expected_sha256,
        "checksum_match": match,
        "archive_crc_status": crc,
        "html_error_page": html_err,
        "empty_file": empty,
        "status": status,
        "checked_at": checked_at,
    }
