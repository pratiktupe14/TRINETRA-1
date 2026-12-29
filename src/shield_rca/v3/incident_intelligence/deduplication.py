"""Deterministic evidence deduplication & idempotency (Phase 9.8).

Fixes the historical Phase 9.6 6-column dedup bug by hashing ALL canonical attributes
plus source_event_id when present, preserving legitimate same-second distinct events.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from shield_rca.v3.incident_intelligence.evidence_contracts import EvidenceRecord


def compute_idempotency_key(ev: EvidenceRecord) -> str:
    """Full-attribute deterministic key (never collapses distinct same-second events)."""
    canonical = {
        "ns": ev.source_namespace,
        "dom": ev.source_domain,
        "sys": ev.source_system,
        "src_id": ev.source_event_id,
        "ts": ev.observed_at_num,
        "cls": ev.evidence_class,
        "sev": ev.severity,
        "ent": ev.entity_refs,
        "sum": ev.summary,
        "attr": ev.raw_attributes,
    }
    blob = json.dumps(canonical, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def classify_ingestion(ev: EvidenceRecord, seen_keys: set[str], seen_source_ids: dict[str, str], *, is_replay: bool = False) -> dict[str, Any]:
    """Classify ingestion event cleanly without dropping legitimate repeated observations."""
    ikey = compute_idempotency_key(ev)
    if ikey in seen_keys:
        return {
            "idempotency_key": ikey,
            "decision": "REPLAYED_DUPLICATE" if is_replay else "EXACT_DUPLICATE",
            "persist": False,
            "reason": "Identical full-attribute idempotency key already ingested.",
        }
    src_ref = f"{ev.source_namespace}|{ev.source_system}|{ev.source_event_id}" if ev.source_event_id else ""
    if src_ref and src_ref in seen_source_ids:
        return {
            "idempotency_key": ikey,
            "decision": "INCIDENT_UPDATE_OR_REVISED",
            "persist": True,
            "duplicate_of": seen_source_ids[src_ref],
            "reason": "Same source_event_id with updated attributes retained for provenance.",
        }
    seen_keys.add(ikey)
    if src_ref:
        seen_source_ids[src_ref] = ev.evidence_id
    return {
        "idempotency_key": ikey,
        "decision": "ACCEPTED_REPLAY" if is_replay else "ACCEPTED_NEW",
        "persist": True,
        "reason": "Distinct full-attribute observation persisted.",
    }
