"""Hardened privacy, formula-injection, macro, junction & opaque-ID guards (Phase 9.5.1)."""

from __future__ import annotations

import hashlib
import html
import os
import re
import stat
import secrets
from pathlib import Path
from typing import Any

SECRET_RX = re.compile(r"(password|passwd|secret|token|cookie|apikey|api_key|bearer)\s*[:=]\s*\S+", re.I)
TOKEN_VALUE_RX = re.compile(r"\b(sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b")
EMAIL_RX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
OPAQUE_ID_RX = re.compile(r"^[a-z0-9_-]{8,64}$")

FORBIDDEN_SUFFIXES = frozenset({
    ".db", ".db-wal", ".db-shm", ".sqlite", ".sqlite3",
    ".pt", ".pth", ".joblib", ".pkl", ".pem", ".key",
    ".xlsm", ".xlsb", ".docm", ".pptm", ".exe", ".dll", ".bat", ".ps1", ".sh",
})
MACRO_SUFFIXES = frozenset({".xlsm", ".xlsb", ".xltm", ".docm", ".dotm", ".pptm"})
FORBIDDEN_FILENAMES = frozenset({"cyberheal.db", ".trinetra_operator_token", "id_rsa", "id_ed25519"})
MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB hard cap for viewer uploads
MAX_DECOMPRESSED_RATIO = 50


def pseudonymize(value: str, prefix: str = "dev", namespace: str = "") -> str:
    """Deterministic salted pseudonymization scoped by source namespace."""
    clean = str(value or "unknown").strip()
    ns = f"{namespace}|" if namespace else ""
    digest = hashlib.sha256(f"trinetra-neti-v3|{ns}{prefix}|{clean}".encode("utf-8", errors="replace")).hexdigest()[:12]
    return f"{prefix}_{digest}"


def redact_str(val: str) -> str:
    s = SECRET_RX.sub(r"\1=[REDACTED]", val)
    s = TOKEN_VALUE_RX.sub("[TOKEN_REDACTED]", s)
    return EMAIL_RX.sub("[EMAIL_REDACTED]", s)


def neutralize_spreadsheet_formula(val: Any) -> Any:
    """Prevent CSV/TSV/XLSX formula injection (`=`, `+`, `-`, `@`, `\\t`, `\\r`)."""
    if isinstance(val, str) and val and val[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + val
    return val


def safe_html(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def is_macro_or_executable(path: Path) -> bool:
    return path.suffix.lower() in MACRO_SUFFIXES or path.suffix.lower() in FORBIDDEN_SUFFIXES


def is_reparse_or_junction(path: Path) -> bool:
    """Detect symlinks AND Windows NTFS directory junctions / reparse points."""
    try:
        if path.is_symlink():
            return True
        st = os.lstat(path)
        attrs = getattr(st, "st_file_attributes", 0)
        if attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400):
            return True
    except OSError:
        return False
    return False


def generate_opaque_export_id() -> str:
    return "exp_" + secrets.token_hex(8)


def is_valid_opaque_id(eid: str) -> bool:
    return bool(OPAQUE_ID_RX.match(str(eid or "")))


def validate_safe_export_path(path: Path, allowed_roots: list[Path]) -> tuple[bool, str]:
    try:
        if path.is_symlink() or is_reparse_or_junction(path):
            return False, "REFUSED_SYMLINK_OR_JUNCTION"
        # Check every existing ancestor for symlinks/junctions
        for parent in path.parents:
            if parent.exists() and is_reparse_or_junction(parent):
                return False, "REFUSED_ANCESTOR_JUNCTION"
            if parent == parent.parent:
                break
        resolved = path.resolve()
    except OSError as exc:
        return False, f"REFUSED_RESOLVE: {exc}"
    nl = resolved.name.lower()
    if ".." in path.parts:
        return False, "REFUSED_PATH_TRAVERSAL"
    if nl in FORBIDDEN_FILENAMES or nl == ".env" or nl.startswith(".env."):
        return False, f"REFUSED_PROTECTED_FILE: {nl}"
    if resolved.suffix.lower() in MACRO_SUFFIXES:
        return False, f"REFUSED_MACRO_FORMAT: {resolved.suffix.lower()}"
    if resolved.suffix.lower() in FORBIDDEN_SUFFIXES:
        return False, f"REFUSED_PROTECTED_SUFFIX: {resolved.suffix.lower()}"
    for root in allowed_roots:
        try:
            resolved.relative_to(root.resolve())
            return True, "ALLOWED"
        except ValueError:
            continue
    return False, "REFUSED_OUTSIDE_ALLOWED_ROOTS"


def validate_upload_size(size_bytes: int, max_bytes: int = MAX_UPLOAD_BYTES) -> tuple[bool, str]:
    if size_bytes < 0:
        return False, "INVALID_SIZE"
    if size_bytes > max_bytes:
        return False, f"OVERSIZED_INPUT_MAX_{max_bytes}"
    return True, "OK"
