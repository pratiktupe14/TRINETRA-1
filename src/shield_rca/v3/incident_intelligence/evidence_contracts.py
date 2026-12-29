"""Typed versioned Security Evidence Contract & Event Normalization (Phase 9.8)."""

from __future__ import annotations

import hashlib
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from shield_rca.v3.incident_intelligence.config import (
    EvidenceClass,
    SCHEMA_VERSION,
    SeverityLevel,
)
from shield_rca.v3.incident_intelligence.privacy import pseudonymize, redact_text

SUPPORTED_DOMAINS = frozenset({
    "NETWORK", "ENDPOINT", "IDENTITY", "DETECTION", "THREAT_INTEL",
    "VULNERABILITY", "AI_ANOMALY", "APPLICATION", "SYSTEM_HEALTH",
    "BACKUP_RECOVERY", "CYBERHEAL_INCIDENT", "REPLAY",
})

_SEV_MAP = {
    "info": "INFORMATIONAL", "informational": "INFORMATIONAL", "debug": "INFORMATIONAL",
    "low": "LOW", "minor": "LOW",
    "med": "MEDIUM", "medium": "MEDIUM", "moderate": "MEDIUM", "warn": "MEDIUM", "warning": "MEDIUM",
    "high": "HIGH", "major": "HIGH", "error": "HIGH",
    "crit": "CRITICAL", "critical": "CRITICAL", "fatal": "CRITICAL",
}


def utc_now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def parse_event_time(raw_ts: Any) -> tuple[float | None, str | None, str]:
    """Parse absolute UTC timestamp OR preserve relative numeric offset without inventing UTC.

    Returns: (epoch_or_relative_float, iso_utc_or_None, precision_tag).
    """
    if raw_ts is None or raw_ts == "":
        return None, None, "MISSING"
    if isinstance(raw_ts, (int, float)):
        val = float(raw_ts)
        # Heuristic: POSIX seconds after 2001-09-09 (~1e9) treated as epoch UTC; smaller values are relative!
        if 1_000_000_000.0 <= val <= 4_102_444_800.0:
            iso = datetime.fromtimestamp(val, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            return val, iso, "EPOCH_SECONDS"
        return val, None, "RELATIVE_OFFSET"
    s = str(raw_ts).strip()
    if not s:
        return None, None, "MISSING"
    try:
        fv = float(s)
        return parse_event_time(fv)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S.%f", "%Y/%m/%d %H:%M:%S"):
        try:
            dt = datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
            return dt.timestamp(), dt.strftime("%Y-%m-%dT%H:%M:%SZ"), "UTC_PARSED"
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt = dt.astimezone(timezone.utc)
        return dt.timestamp(), dt.strftime("%Y-%m-%dT%H:%M:%SZ"), "ISO_PARSED"
    except ValueError:
        return None, None, "UNPARSEABLE"


@dataclass
class EvidenceRecord:
    evidence_id: str
    schema_version: str
    source_domain: str
    source_system: str
    source_event_id: str
    source_namespace: str
    observed_at_num: float | None
    observed_at_utc: str | None
    ingested_at_utc: str
    timestamp_precision: str
    evidence_class: str
    entity_refs: list[str]
    summary: str
    severity: str
    confidence: float
    provenance: str
    evidence_quality: str
    missing_fields: list[str]
    privacy_class: str
    authorization_ref: str
    retention_policy: str
    integrity_sha256: str
    expires_at_utc: str | None = None
    derived_from_id: str | None = None
    raw_attributes: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_event(raw: dict[str, Any], *, default_namespace: str = "offline_lab") -> EvidenceRecord:
    """Normalize a raw domain observation into a typed, privacy-safe EvidenceRecord."""
    if not isinstance(raw, dict):
        raise ValueError("Evidence input must be a mapping.")
    dom = str(raw.get("source_domain") or "UNKNOWN").upper().strip()
    if dom not in SUPPORTED_DOMAINS:
        raise ValueError(f"Unsupported source_domain: {dom}")
    ns = str(raw.get("source_namespace") or default_namespace).strip().lower()
    src_sys = str(raw.get("source_system") or dom.lower()).strip()
    src_ev_id = str(raw.get("source_event_id") or "").strip()

    raw_ts = raw.get("observed_at", raw.get("timestamp"))
    ts_num, ts_iso, ts_prec = parse_event_time(raw_ts)

    # Explicit classification — NEVER promote PREDICTED/SIMULATED to OBSERVED silently
    raw_cls = str(raw.get("evidence_class") or "UNKNOWN").upper().strip()
    if raw_cls not in {e.value for e in EvidenceClass}:
        raw_cls = EvidenceClass.UNKNOWN.value

    raw_sev = str(raw.get("severity") or "unknown").lower().strip()
    sev = _SEV_MAP.get(raw_sev, SeverityLevel.UNKNOWN.value)

    conf_raw = raw.get("confidence")
    try:
        conf = max(0.0, min(1.0, float(conf_raw))) if conf_raw is not None else 0.0
    except (TypeError, ValueError):
        conf = 0.0

    # Missing fields accounting (never fabricate!)
    missing: list[str] = []
    if not src_ev_id:
        missing.append("source_event_id")
    if ts_num is None:
        missing.append("observed_at")
    if raw.get("confidence") is None:
        missing.append("confidence")
    if not raw.get("entities"):
        missing.append("entity_refs")

    entities_in = raw.get("entities") or []
    entity_refs: list[str] = []
    for e in entities_in:
        if isinstance(e, dict):
            etype = str(e.get("type") or "ent").lower()
            eval_s = str(e.get("value") or "")
            entity_refs.append(eval_s if eval_s.startswith(f"{etype}_") else pseudonymize(eval_s, ns, prefix=etype[:4]))
        else:
            es = str(e)
            entity_refs.append(es if "_" in es and len(es) >= 12 else pseudonymize(es, ns, prefix="ent"))
    entity_refs = sorted(set(entity_refs))

    summary = redact_text(str(raw.get("summary") or f"{dom} observation"))[:400]
    ing_now = utc_now_iso()
    integrity_payload = f"{dom}|{ns}|{src_sys}|{src_ev_id}|{ts_num}|{raw_cls}|{sev}|{','.join(entity_refs)}|{summary}"
    integrity_sha = hashlib.sha256(integrity_payload.encode("utf-8")).hexdigest()
    ev_id = str(raw.get("evidence_id") or f"ev_{integrity_sha[:16]}")
    quality = "COMPLETE" if not missing else ("PARTIAL" if len(missing) <= 2 else "DEGRADED")

    return EvidenceRecord(
        evidence_id=ev_id,
        schema_version=SCHEMA_VERSION,
        source_domain=dom,
        source_system=src_sys,
        source_event_id=src_ev_id,
        source_namespace=ns,
        observed_at_num=ts_num,
        observed_at_utc=ts_iso,
        ingested_at_utc=ing_now,
        timestamp_precision=ts_prec,
        evidence_class=raw_cls,
        entity_refs=entity_refs,
        summary=summary,
        severity=sev,
        confidence=round(conf, 4),
        provenance=str(raw.get("provenance") or src_sys)[:200],
        evidence_quality=quality,
        missing_fields=missing,
        privacy_class=str(raw.get("privacy_class") or "PSEUDONYMOUS_INTERNAL"),
        authorization_ref=str(raw.get("authorization_ref") or "OFFLINE_RESEARCH_ONLY"),
        retention_policy=str(raw.get("retention_policy") or "LOCAL_90D"),
        integrity_sha256=integrity_sha,
        expires_at_utc=raw.get("expires_at_utc"),
        derived_from_id=raw.get("derived_from_id"),
        raw_attributes={k: v for k, v in (raw.get("attributes") or {}).items() if not isinstance(v, (bytes, bytearray))},
    )
