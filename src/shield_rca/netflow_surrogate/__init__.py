"""TRINETRA Phase 3.3: Native 14-D NetFlow / Argus Surrogate Model Package."""

from .feature_extractor import NetFlowFeatureExtractor
from .offline_integration import (
    HostLevelNetFlowAggregator,
    HostNetFlowFinding,
    NativeNetFlowPipeline,
    discover_offline_netflow_sources,
    native_netflow_pipeline,
)
from .surrogate_model import NetFlowSurrogateModel

__all__ = [
    "HostLevelNetFlowAggregator",
    "HostNetFlowFinding",
    "NativeNetFlowPipeline",
    "NetFlowFeatureExtractor",
    "NetFlowSurrogateModel",
    "discover_offline_netflow_sources",
    "native_netflow_pipeline",
]
