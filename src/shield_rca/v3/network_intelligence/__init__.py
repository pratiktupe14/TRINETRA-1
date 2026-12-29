"""TRINETRA v3.0 Phase 9.5 — Advanced Network Behavioural Intelligence.

Strictly passive, metadata-only, privacy-preserving network observability,
Network Digital Twin, Universal Data Viewer/Export, and cross-domain correlation.
Zero import-time collection, DB initialization, or background execution side effects.
SAFE_MODE=True | HOST_DISABLED | DESIGN_ONLY_DISABLED.
"""

__all__ = ["NetworkIntelligenceV3Service"]


def __getattr__(name: str):
    if name == "NetworkIntelligenceV3Service":
        from shield_rca.v3.network_intelligence.service import NetworkIntelligenceV3Service
        return NetworkIntelligenceV3Service
    raise AttributeError(name)
