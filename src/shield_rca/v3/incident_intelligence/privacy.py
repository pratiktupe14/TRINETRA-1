"""Privacy, namespace-scoped pseudonymization, redaction & input safety (Phase 9.8)."""

from __future__ import annotations

import hashlib
import re
from typing import Any

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{2,120}$")
_SENSITIVE_KEY_RE = re.compile(
    r"(password|secret|token|api[_-]?key|credential|auth[_-]?header|private[_-]?key|cookie|session[_-]?key)",
    re.IGNORECASE,
)
_IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def pseudonymize(value: str, namespace: str, *, prefix: str = "ent") -> str:
    """Deterministic namespace-scoped pseudonym; prevents cross-namespace entity collisions."""
    clean_ns = (namespace or "default").strip().lower()
    clean_val = (value or "").strip()
    if not clean_val:
        return f"{prefix}_unknown"
    digest = hashlib.sha256(f"trinetra-v3|{clean_ns}|{clean_val}".encode("utf-8")).hexdigest()[:12]
    return f"{prefix}_{clean_ns[:6]}_{digest}"


def is_safe_id(value: str) -> bool:
    return bool(value and SAFE_ID_RE.match(value))


def redact_mapping(obj: Any, *, redact_ips: bool = True) -> Any:
    """Recursively strip credentials/secrets and optionally mask raw IPv4 addresses."""
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            if _SENSITIVE_KEY_RE.search(str(k)):
                out[k] = "[REDACTED]"
            else:
                out[k] = redact_mapping(v, redact_ips=redact_ips)
        return out
    if isinstance(obj, list):
        return [redact_mapping(x, redact_ips=redact_ips) for x in obj]
    if isinstance(obj, str) and redact_ips:
        return _IP_RE.sub("[IP_REDACTED]", obj)
    return obj


def redact_text(text: str, *, redact_ips: bool = True) -> str:
    out = re.sub(r"(Bearer\s+)[A-Za-z0-9._-]+", r"\1[REDACTED]", text or "", flags=re.IGNORECASE)
    if redact_ips:
        out = _IP_RE.sub("[IP_REDACTED]", out)
    return out
