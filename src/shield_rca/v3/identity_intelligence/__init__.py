"""TRINETRA v3.0 Phase 9.6 — Advanced Identity & Authentication Intelligence (UEBA).

Strictly passive, privacy-preserving, metadata-only defensive identity analytics,
Identity Digital Twin, and governed read-only account recovery advisories.
Zero import-time collection, DB mutations, credential collection, or account actions.
SAFE_MODE=True | HOST_DISABLED | DESIGN_ONLY_DISABLED | COLLECTION_DISABLED default.
"""

__all__ = ["IdentityIntelligenceV3Service"]


def __getattr__(name: str):
    if name == "IdentityIntelligenceV3Service":
        from shield_rca.v3.identity_intelligence.service import IdentityIntelligenceV3Service
        return IdentityIntelligenceV3Service
    raise AttributeError(name)
