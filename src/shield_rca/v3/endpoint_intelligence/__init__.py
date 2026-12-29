"""TRINETRA v3.0 Phase 9.4 — Advanced Endpoint Intelligence Subsystem.

Extends existing Phase 7.1 `shield_rca.v2.endpoint` collectors, FIM, state encoder, and
anomaly detector with explicit operator telemetry authorization (COLLECTION_DISABLED by
default), privacy redaction, isolated SQLite WAL + Parquet + DuckDB storage, Phase 9.3.1
detection bridge, Phase 9.2 private KG context, and Guardian-isolated CyberHeal advisory.

SAFE_MODE=True | HOST_DISABLED | DESIGN_ONLY_DISABLED.
"""

from shield_rca.v3.endpoint_intelligence.service import EndpointIntelligenceV3Service

__all__ = ["EndpointIntelligenceV3Service"]
