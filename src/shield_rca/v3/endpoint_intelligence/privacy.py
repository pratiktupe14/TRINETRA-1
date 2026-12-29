"""Privacy minimization, pseudonymous IDs, redaction & protected-path refusal (Phase 9.4)."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

SECRET_PATTERNS = [
    (re.compile(r"(password|passwd|pwd|secret|token|apikey|api_key|bearer|cookie|sessionid)\s*[:=]\s*\S+", re.I), r"\1=[REDACTED]"),
    (re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.I), "Bearer [REDACTED]"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[EMAIL_REDACTED]"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"), "[PRIVATE_KEY_REDACTED]"),
]

FORBIDDEN_FIM_PARTS = frozenset({
    ".git", ".venv", ".venv_cuda", "venv", "node_modules", "__pycache__",
    ".pytest_cache", ".ssh", ".aws", ".gnupg", "credentials", "cookies",
    "chrome", "firefox", "edge", "browser", "passwords", "wallets",
})

FORBIDDEN_FIM_SUFFIXES = frozenset({
    ".db", ".db-wal", ".db-shm", ".sqlite", ".pt", ".pth", ".joblib", ".pkl",
    ".env", ".pem", ".key", ".pfx", ".p12", ".kdbx",
})

FORBIDDEN_FIM_FILENAMES = frozenset({
    "cyberheal.db", ".trinetra_operator_token", "id_rsa", "id_ed25519", "cookies",
    "login data", "web data", "local state",
})


def pseudonymize_identifier(raw_value: str, salt: str = "trinetra-ep-v3") -> str:
    return "ep_" + hashlib.sha256(f"{salt}|{raw_value}".encode("utf-8", errors="replace")).hexdigest()[:12]


def redact_text(value: str) -> tuple[str, bool]:
    out = value
    changed = False
    for rx, rep in SECRET_PATTERNS:
        nxt = rx.sub(rep, out)
        if nxt != out:
            changed = True
            out = nxt
    return out, changed


def redact_mapping(data: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    out: dict[str, Any] = {}
    any_redacted = False
    for k, v in data.items():
        kl = str(k).lower()
        if any(s in kl for s in ("password", "passwd", "secret", "token", "cookie", "authorization", "private_key", "credential")):
            out[k] = "[REDACTED]"
            any_redacted = True
        elif isinstance(v, str):
            rv, ch = redact_text(v)
            out[k] = rv
            any_redacted = any_redacted or ch
        elif isinstance(v, dict):
            rv, ch = redact_mapping(v)
            out[k] = rv
            any_redacted = any_redacted or ch
        else:
            out[k] = v
    return out, any_redacted


def validate_fim_path(target_path: Path, allowed_roots: list[Path]) -> tuple[bool, str]:
    """Refuse traversal, symlink escape, forbidden dirs, protected artifacts & DBs."""
    try:
        if target_path.is_symlink():
            return False, "REFUSED_SYMLINK"
        resolved = target_path.resolve()
    except OSError as exc:
        return False, f"REFUSED_RESOLVE_ERROR: {exc}"

    name_low = resolved.name.lower()
    if name_low in FORBIDDEN_FIM_FILENAMES or name_low == ".env" or name_low.startswith(".env."):
        return False, f"REFUSED_PROTECTED_FILE: {name_low}"
    if resolved.suffix.lower() in FORBIDDEN_FIM_SUFFIXES:
        return False, f"REFUSED_PROTECTED_SUFFIX: {resolved.suffix.lower()}"
    for part in resolved.parts:
        if part.lower() in FORBIDDEN_FIM_PARTS:
            return False, f"REFUSED_EXCLUDED_DIRECTORY: {part}"

    if not allowed_roots:
        return False, "REFUSED_NO_AUTHORIZED_ROOTS"
    for root in allowed_roots:
        try:
            rr = root.resolve()
            resolved.relative_to(rr)
            return True, "ALLOWED"
        except ValueError:
            continue
    return False, "REFUSED_OUTSIDE_AUTHORIZED_ROOTS"


def default_retention_policy() -> dict[str, Any]:
    return {
        "raw_resource_retention_days": 14,
        "event_metadata_retention_days": 30,
        "parquet_archive_retention_days": 90,
        "max_sqlite_size_mb": 250,
        "auto_delete_user_files": False,
        "upload_to_external_services": False,
        "collect_full_command_lines": False,
        "collect_keystrokes_or_screenshots": False,
        "inspect_process_memory": False,
    }
