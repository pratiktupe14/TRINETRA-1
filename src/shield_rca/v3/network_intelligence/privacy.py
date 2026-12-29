"""Privacy minimization, pseudonymization, formula-injection guard & path safety (Phase 9.5)."""

from __future__ import annotations

import hashlib
import html
import re
from pathlib import Path
from typing import Any

SECRET_RX = re.compile(r"(password|passwd|secret|token|cookie|apikey|api_key|bearer)\s*[:=]\s*\S+", re.I)
EMAIL_RX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
FORBIDDEN_SUFFIXES = frozenset({".db", ".db-wal", ".db-shm", ".sqlite", ".pt", ".pth", ".joblib", ".pkl", ".pem", ".key"})
FORBIDDEN_FILENAMES = frozenset({"cyberheal.db", ".trinetra_operator_token", "id_rsa", "id_ed25519"})


def pseudonymize(value: str, prefix: str = "dev") -> str:
    clean = str(value or "unknown").strip()
    return f"{prefix}_" + hashlib.sha256(f"trinetra-neti-v3|{prefix}|{clean}".encode("utf-8", errors="replace")).hexdigest()[:12]


def redact_str(val: str) -> str:
    s = SECRET_RX.sub(r"\1=[REDACTED]", val)
    return EMAIL_RX.sub("[EMAIL_REDACTED]", s)


def neutralize_spreadsheet_formula(val: Any) -> Any:
    """Prevent CSV/XLSX formula injection (`=`, `+`, `-`, `@`, `\t`, `\r`)."""
    if isinstance(val, str) and val and val[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + val
    return val


def safe_html(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def validate_safe_export_path(path: Path, allowed_roots: list[Path]) -> tuple[bool, str]:
    try:
        if path.is_symlink():
            return False, "REFUSED_SYMLINK"
        resolved = path.resolve()
    except OSError as exc:
        return False, f"REFUSED_RESOLVE: {exc}"
    nl = resolved.name.lower()
    if nl in FORBIDDEN_FILENAMES or nl == ".env" or nl.startswith(".env."):
        return False, f"REFUSED_PROTECTED_FILE: {nl}"
    if resolved.suffix.lower() in FORBIDDEN_SUFFIXES:
        return False, f"REFUSED_PROTECTED_SUFFIX: {resolved.suffix.lower()}"
    for root in allowed_roots:
        try:
            resolved.relative_to(root.resolve())
            return True, "ALLOWED"
        except ValueError:
            continue
    return False, "REFUSED_OUTSIDE_ALLOWED_ROOTS"
