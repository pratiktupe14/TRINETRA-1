"""Privacy redaction, safe path boundaries & authorization guards for Phase 9.13."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .config import PROTECTED_FILENAMES

_SECRET_KEY_PAT = re.compile(r"(key|secret|token|password|credential|private)", re.IGNORECASE)


def redact_sensitive(obj: Any) -> Any:
    """Recursively redact encryption keys, secrets, tokens, and sensitive fields."""
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            if _SECRET_KEY_PAT.search(str(k)) and str(k) not in {"key_id", "key_provider_status", "key_rotation_ready", "plaintext_key_exposed", "plaintext_keys_exposed", "key_count"}:
                out[k] = "[REDACTED]"
            else:
                out[k] = redact_sensitive(v)
        return out
    if isinstance(obj, list):
        return [redact_sensitive(x) for x in obj]
    return obj


def is_safe_child_path(candidate: Path, allowed_root: Path) -> bool:
    """Prevent path traversal, drive-root targets, symlinks, and protected artifacts."""
    try:
        cand_raw = str(candidate)
        if ".." in Path(cand_raw).parts:
            return False
        root_res = allowed_root.resolve(strict=False)
        cand_res = candidate.resolve(strict=False)
        if cand_res == root_res or cand_res == Path(cand_res.anchor):
            return False
        if candidate.is_symlink():
            return False
        if cand_res.name.lower() in PROTECTED_FILENAMES:
            return False
        # Strict containment check
        return cand_res.is_relative_to(root_res)
    except Exception:
        return False


def assert_safe_relative_name(rel_path: str) -> str:
    """Ensure manifest relative path cannot escape destination directory."""
    norm = rel_path.replace("\\", "/").strip()
    if not norm or norm.startswith("/") or ":" in norm or ".." in norm.split("/"):
        raise ValueError(f"UNSAFE_RELATIVE_PATH:{rel_path}")
    return norm


def is_safe_restore_destination(dest: Path, allowed_roots: list[Path]) -> tuple[bool, str]:
    """Validate destination is inside explicitly allowed disposable roots only."""
    cand_name = dest.name.lower()
    if cand_name in PROTECTED_FILENAMES:
        return False, "PROTECTED_ARTIFACT_TARGET"
    if ".." in dest.parts:
        return False, "PATH_TRAVERSAL_REJECTED"
    if dest.exists() and dest.is_symlink():
        return False, "SYMLINK_TARGET_REJECTED"
    resolved = dest.resolve(strict=False)
    if resolved == Path(resolved.anchor):
        return False, "DRIVE_ROOT_REJECTED"
    for r in allowed_roots:
        r_res = r.resolve(strict=False)
        if resolved.is_relative_to(r_res) and resolved != r_res:
            return True, "ALLOWED_DISPOSABLE_DESTINATION"
    return False, "OUTSIDE_REGISTERED_FIXTURE_ROOT"


def ensure_no_symlink_escape(base: Path) -> bool:
    """Verify no entry under base is a symlink pointing outside base."""
    if not base.exists():
        return True
    base_res = base.resolve()
    for root, dirs, files in os.walk(base, followlinks=False):
        for name in dirs + files:
            p = Path(root) / name
            if p.is_symlink():
                try:
                    target = p.resolve(strict=True)
                    if not target.is_relative_to(base_res):
                        return False
                except Exception:
                    return False
    return True
