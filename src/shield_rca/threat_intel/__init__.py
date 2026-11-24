"""TRINETRA Threat Intelligence & Multi-Signal Correlation Module.

Exports:
- SignalType, SignalStatus, SeverityLevel, SignalEvidence
- ThreatIndicator, IndicatorType, ThreatIntelStore, threat_intel_store
- AssetCriticality, AssetRole, AssetRecord, MaintenanceWindow, AssetContextStore, asset_context_store
- AssessmentCategory, RecommendedAction, ThreatAssessment, ThreatCase, MultiSignalCorrelationEngine, correlation_engine
- CyberHealThreatBridge, cyberheal_bridge
"""

from .asset_store import (
    AssetContextAdapter,
    AssetContextStore,
    AssetCriticality,
    AssetRecord,
    AssetRole,
    MaintenanceWindow,
    asset_context_store,
)
from .cyberheal_bridge import CyberHealThreatBridge, cyberheal_bridge
from .engine import (
    AssessmentCategory,
    MultiSignalCorrelationEngine,
    RecommendedAction,
    ThreatAssessment,
    ThreatCase,
    correlation_engine,
)
from .ioc_store import (
    IndicatorType,
    ThreatIndicator,
    ThreatIntelSignalAdapter,
    ThreatIntelStore,
    threat_intel_store,
)
from .signals import (
    NetworkBehaviourAdapter,
    SentinelSignalAdapter,
    SeverityLevel,
    SignalEvidence,
    SignalStatus,
    SignalType,
    TemporalProgressionAdapter,
    WorldModelSignalAdapter,
)

__all__ = [
    "SignalType",
    "SignalStatus",
    "SeverityLevel",
    "SignalEvidence",
    "WorldModelSignalAdapter",
    "SentinelSignalAdapter",
    "TemporalProgressionAdapter",
    "NetworkBehaviourAdapter",
    "ThreatIndicator",
    "IndicatorType",
    "ThreatIntelStore",
    "ThreatIntelSignalAdapter",
    "threat_intel_store",
    "AssetCriticality",
    "AssetRole",
    "AssetRecord",
    "MaintenanceWindow",
    "AssetContextStore",
    "AssetContextAdapter",
    "asset_context_store",
    "AssessmentCategory",
    "RecommendedAction",
    "ThreatAssessment",
    "ThreatCase",
    "MultiSignalCorrelationEngine",
    "correlation_engine",
    "CyberHealThreatBridge",
    "cyberheal_bridge",
]

