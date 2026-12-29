"""TRINETRA v3.0 Phase 9.7 — Advanced AI Anomaly Detection & Governed Shadow Inference.

Zero import-time CUDA initialization, training, large data loading, or DB mutations.
SAFE_MODE=True | SHADOW_RESEARCH_DISABLED default | Zero production promotion.
"""

__all__ = ["AnomalyIntelligenceV3Service"]


def __getattr__(name: str):
    if name == "AnomalyIntelligenceV3Service":
        from shield_rca.v3.anomaly_intelligence.service import AnomalyIntelligenceV3Service
        return AnomalyIntelligenceV3Service
    raise AttributeError(name)
