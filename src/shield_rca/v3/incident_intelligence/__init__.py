"""TRINETRA v3.0 Phase 9.8 — Unified Cross-Domain Incident Intelligence.

Lazy import-safe facade: zero import-time DB access, processing, or background threads.
SAFE_MODE=True | Advisory-only | Zero legacy cyberheal.db mutation.
"""

__all__ = ["IncidentIntelligenceV3Service"]


def __getattr__(name: str):
    if name == "IncidentIntelligenceV3Service":
        from shield_rca.v3.incident_intelligence.service import IncidentIntelligenceV3Service
        return IncidentIntelligenceV3Service
    raise AttributeError(name)
