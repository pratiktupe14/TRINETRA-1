"""Evidence-backed Entity Resolution with strict namespace isolation (Phase 9.8)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class EntityAssociation:
    association_id: str
    entity_a: str
    entity_b: str
    namespace_a: str
    namespace_b: str
    status: str  # EXACT_MATCH | APPROVED_MAPPING | AMBIGUOUS_SHARED_DEVICE | CONFLICTING_EVIDENCE | INCOMPATIBLE_NAMESPACE | EXPIRED_MAPPING
    confidence: float
    justification: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def resolve_entities(
    entity_a: str,
    namespace_a: str,
    entity_b: str,
    namespace_b: str,
    *,
    approved_mappings: dict[tuple[str, str, str], dict[str, Any]] | None = None,
    shared_devices: set[str] | None = None,
    now_epoch: float | None = None,
) -> EntityAssociation:
    """Resolve whether two pseudonymous entities refer to the same asset/actor safely."""
    na = (namespace_a or "").strip().lower()
    nb = (namespace_b or "").strip().lower()
    aid = f"ea_{na[:6]}_{entity_a[:12]}_{entity_b[:12]}"

    # Never silently merge identities across unrelated source namespaces!
    if na != nb:
        return EntityAssociation(
            association_id=aid, entity_a=entity_a, entity_b=entity_b,
            namespace_a=na, namespace_b=nb, status="INCOMPATIBLE_NAMESPACE",
            confidence=0.0,
            justification=f"Refused cross-namespace merge ({na} != {nb}).",
        )
    if not entity_a or not entity_b:
        return EntityAssociation(
            association_id=aid, entity_a=entity_a, entity_b=entity_b,
            namespace_a=na, namespace_b=nb, status="CONFLICTING_EVIDENCE",
            confidence=0.0, justification="Missing entity identifier.",
        )
    if entity_a == entity_b:
        if shared_devices and entity_a in shared_devices:
            return EntityAssociation(
                association_id=aid, entity_a=entity_a, entity_b=entity_b,
                namespace_a=na, namespace_b=nb, status="AMBIGUOUS_SHARED_DEVICE",
                confidence=0.55,
                justification="Shared device does not uniquely identify a single person or session.",
            )
        return EntityAssociation(
            association_id=aid, entity_a=entity_a, entity_b=entity_b,
            namespace_a=na, namespace_b=nb, status="EXACT_MATCH",
            confidence=0.95, justification="Exact pseudonymous identifier match within same namespace.",
        )
    if approved_mappings:
        key = (na, min(entity_a, entity_b), max(entity_a, entity_b))
        rec = approved_mappings.get(key)
        if rec:
            exp = rec.get("expires_epoch")
            if exp is not None and now_epoch is not None and now_epoch > float(exp):
                return EntityAssociation(
                    association_id=aid, entity_a=entity_a, entity_b=entity_b,
                    namespace_a=na, namespace_b=nb, status="EXPIRED_MAPPING",
                    confidence=0.0, justification="Approved mapping expired before observation time.",
                )
            if rec.get("conflict"):
                return EntityAssociation(
                    association_id=aid, entity_a=entity_a, entity_b=entity_b,
                    namespace_a=na, namespace_b=nb, status="CONFLICTING_EVIDENCE",
                    confidence=0.2, justification=str(rec.get("reason") or "Conflicting mapping evidence."),
                )
            return EntityAssociation(
                association_id=aid, entity_a=entity_a, entity_b=entity_b,
                namespace_a=na, namespace_b=nb, status="APPROVED_MAPPING",
                confidence=round(float(rec.get("confidence", 0.8)), 3),
                justification=str(rec.get("reason") or "Explicit approved mapping."),
            )
    return EntityAssociation(
        association_id=aid, entity_a=entity_a, entity_b=entity_b,
        namespace_a=na, namespace_b=nb, status="CONFLICTING_EVIDENCE",
        confidence=0.0, justification="No approved mapping links these distinct identifiers.",
    )
