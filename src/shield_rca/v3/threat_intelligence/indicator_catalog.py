"""Offline indicator validator, normalizer & URL defanger (Phase 9.2).

NEVER resolves domains, NEVER contacts external indicator destinations.
"""

from __future__ import annotations

import ipaddress
import re
from typing import Any

from shield_rca.v3.threat_intelligence.models import IndicatorType

_HEX_RE = re.compile(r"^[0-9a-fA-F]+$")
_DOMAIN_RE = re.compile(r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))+$")


def defang_indicator(value: str, ind_type: IndicatorType | str) -> str:
    """Defang URLs, domains, and IPs so they are never accidentally clickable."""
    t = (ind_type.value if isinstance(ind_type, IndicatorType) else str(ind_type)).upper()
    s = (value or "").strip()
    if t == "URL":
        s = re.sub(r"^https://", "hxxps://", s, flags=re.I)
        s = re.sub(r"^http://", "hxxp://", s, flags=re.I)
        return s.replace(".", "[.]")
    if t in {"DOMAIN", "IPV4"}:
        return s.replace(".", "[.]")
    return s


def validate_and_normalize_indicator(raw_value: str) -> tuple[str | None, IndicatorType | None]:
    """Validate and normalize an offline indicator without network lookups."""
    s = (raw_value or "").strip()
    if not s:
        return None, None
    # Hashes
    if _HEX_RE.match(s):
        if len(s) == 64:
            return s.lower(), IndicatorType.SHA256
        if len(s) == 40:
            return s.lower(), IndicatorType.SHA1
        if len(s) == 32:
            return s.lower(), IndicatorType.MD5
    # URLs
    if s.lower().startswith(("http://", "https://", "hxxp://", "hxxps://")):
        return s.replace("hxxps://", "https://").replace("hxxp://", "http://").replace("[.]", "."), IndicatorType.URL
    # IP addresses
    cleaned_ip = s.replace("[.]", ".")
    try:
        ip = ipaddress.ip_address(cleaned_ip)
        return str(ip), IndicatorType.IPV4 if ip.version == 4 else IndicatorType.IPV6
    except ValueError:
        pass
    # Domain
    dom = s.replace("[.]", ".").lower().rstrip(".")
    if _DOMAIN_RE.match(dom):
        return dom, IndicatorType.DOMAIN
    return None, None


def evaluate_indicator_validity(indicator: dict[str, Any], *, now_iso: str) -> str:
    """Distinguish ACTIVE, EXPIRED, REVOKED, or UNKNOWN indicator validity."""
    st = str(indicator.get("validity_state") or "").upper()
    if st == "REVOKED":
        return "REVOKED"
    exp = indicator.get("expires_at")
    if exp and str(exp) < now_iso:
        return "EXPIRED"
    return st or "ACTIVE"
