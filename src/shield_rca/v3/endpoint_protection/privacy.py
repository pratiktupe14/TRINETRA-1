"""Privacy redaction, safe root boundaries, symlink/junction & protected-file guards."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from .config import PROTECTED_FILENAMES

_SENSITIVE_KEY = re.compile(r"(secret|token|password|credential|private_key|api_key|cmdline|command_line)", re.IGNORECASE)


def redact_sensitive(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {
            k: ("[REDACTED]" if _SENSITIVE_KEY.search(str(k)) else redact_sensitive(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [redact_sensitive(x) for x in obj]
    return obj


def escape_html(text: str) -> str:
    return html.escape(str(text), quote=True)


def neutralize_formula(val: Any) -> str:
    s = str(val if val is not None else "")
    return ("'" + s) if (s and s[0] in ("=", "+", "-", "@", "\t", "\r")) else s


def is_safe_fixture_path(candidate: Path, allowed_root: Path) -> tuple[bool, str]:
    """Reject traversal, symlinks/junctions, drive roots, protected files & outside roots."""
    try:
        if ".." in candidate.parts:
            return False, "PATH_TRAVERSAL_REJECTED"
        if candidate.is_symlink():
            return False, "SYMLINK_REJECTED"
        # Windows junction check (Python 3.12+)
        if hasattr(candidate, "is_junction") and candidate.is_junction():
            return False, "JUNCTION_REJECTED"
        cand_res = candidate.resolve(strict=False)
        root_res = allowed_root.resolve(strict=False)
        if cand_res == Path(cand_res.anchor):
            return False, "DRIVE_ROOT_REJECTED"
        if cand_res.name.lower() in PROTECTED_FILENAMES or cand_res.name.startswith(".env"):
            return False, "PROTECTED_ARTIFACT_REJECTED"
        if not cand_res.is_relative_to(root_res) or cand_res == root_res:
            return False, "OUTSIDE_ALLOWED_ROOT"
        return True, "ALLOWED_DISPOSABLE_PATH"
    except Exception as exc:
        return False, f"BOUNDARY_ERROR:{exc}"
