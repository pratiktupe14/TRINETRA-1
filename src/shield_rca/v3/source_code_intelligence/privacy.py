"""Privacy redaction, HTML escaping, CSV formula neutralization & repo containment."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from .config import PROTECTED_FILENAMES, TRINETRA_REPO_ROOT

_SECRET_PAT = re.compile(r"(secret|token|password|api_key|private_key|credential|auth_header)", re.IGNORECASE)
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def redact_data(obj: Any) -> Any:
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            if _SECRET_PAT.search(str(k)):
                out[k] = "[REDACTED]"
            else:
                out[k] = redact_data(v)
        return out
    if isinstance(obj, list):
        return [redact_data(x) for x in obj]
    return obj


def escape_source_for_preview(text: str) -> str:
    """Strictly HTML-escape preview text so untrusted strings cannot inject markup."""
    return html.escape(text, quote=True)


def neutralize_csv_cell(val: Any) -> str:
    """Prevent spreadsheet formula injection on exported CSV/TSV/XLSX cells."""
    s = str(val if val is not None else "")
    if s and s[0] in _FORMULA_PREFIXES:
        return "'" + s
    return s


def is_protected_repo_path(target: Path) -> bool:
    """Prevent the automated repair engine from ever mutating TRINETRA itself."""
    try:
        t_res = target.resolve(strict=False)
        repo_res = TRINETRA_REPO_ROOT.resolve(strict=False)
        if t_res == repo_res or t_res.is_relative_to(repo_res):
            return True
        if t_res.name.lower() in PROTECTED_FILENAMES:
            return True
        if t_res.name.startswith(".env"):
            return True
        return False
    except Exception:
        return True


def is_safe_fixture_child(candidate: Path, fixture_root: Path) -> bool:
    try:
        if ".." in candidate.parts:
            return False
        if candidate.is_symlink():
            return False
        if is_protected_repo_path(candidate):
            return False
        r = fixture_root.resolve(strict=False)
        c = candidate.resolve(strict=False)
        return c.is_relative_to(r) and c != r
    except Exception:
        return False
