"""Privacy minimization, namespace-scoped pseudonymization & secret redaction (Phase 9.6).

Reuses Phase 9.5.1 path/macro/junction/formula/opaque-ID guards without duplication.
Never stores passwords, MFA codes, session cookies, private keys, or raw tokens.
"""

from __future__ import annotations

import hashlib
import re

from shield_rca.v3.network_intelligence.privacy import (
    generate_opaque_export_id,
    is_macro_or_executable,
    is_reparse_or_junction,
    is_valid_opaque_id,
    neutralize_spreadsheet_formula,
    redact_str,
    safe_html,
    validate_safe_export_path,
    validate_upload_size,
)

ID_SECRET_RX = re.compile(
    r"(password|passwd|pwd|ntlm|kerberos_ticket|tgt|session_cookie|cookie|mfa_code|totp|otp|recovery_code|secret|token|apikey|api_key|bearer)\s*[:=]\s*\S+",
    re.I,
)


def pseudonymize_identity(raw_value: str, *, namespace: str, prefix: str = "id") -> str:
    """Deterministic salted pseudonymization strictly scoped by source namespace."""
    clean = str(raw_value or "unknown").strip()
    if not namespace:
        raise ValueError("Source namespace is mandatory for identity pseudonymization.")
    digest = hashlib.sha256(f"trinetra-idi-v3|{namespace}|{prefix}|{clean}".encode("utf-8", errors="replace")).hexdigest()[:12]
    return f"{prefix}_{digest}"


def redact_identity_text(val: str) -> str:
    """Redact credentials, MFA codes, cookies, tickets, secrets & email addresses."""
    return redact_str(ID_SECRET_RX.sub(r"\1=[REDACTED]", str(val or "")))


def is_credential_field_name(col: str) -> bool:
    cl = str(col or "").strip().lower()
    return any(
        tok in cl
        for tok in ("password", "passwd", "pwd_hash", "ntlm", "secret", "cookie", "session_token", "totp", "mfa_code", "recovery_code", "private_key", "api_key")
    )


__all__ = [
    "generate_opaque_export_id",
    "is_credential_field_name",
    "is_macro_or_executable",
    "is_reparse_or_junction",
    "is_valid_opaque_id",
    "neutralize_spreadsheet_formula",
    "pseudonymize_identity",
    "redact_identity_text",
    "safe_html",
    "validate_safe_export_path",
    "validate_upload_size",
]
