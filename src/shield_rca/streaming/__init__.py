"""TRINETRA Streaming & Real-Time Network Monitoring Package."""

from .capture_adapter import (
    BaseCaptureAdapter,
    CaptureMode,
    CaptureStatus,
    FixturePacketInjectionAdapter,
    PcapReplayCaptureAdapter,
    ScapyLiveCaptureAdapter,
    get_available_interfaces,
)
from .events import MonitoringEvent, MonitoringEventType
from .live_capture_governance import (
    CaptureAuthorizationError,
    CaptureResourceError,
    LiveCaptureAuthorization,
    evaluate_resource_gate,
    get_available_interfaces_detailed,
    live_authorization_gate,
    probe_capture_readiness,
)
from .live_monitoring_service import (
    LiveMonitoringService,
    MonitoringConfig,
    live_monitoring_service,
)
from .realtime_flow_aggregator import CompletedFlow, RealtimeFlowAggregator
from .temporal_window_engine import TemporalWindowEngine

__all__ = [
    # Capture Adapters & Modes
    "BaseCaptureAdapter",
    "ScapyLiveCaptureAdapter",
    "PcapReplayCaptureAdapter",
    "FixturePacketInjectionAdapter",
    "CaptureStatus",
    "CaptureMode",
    "get_available_interfaces",
    "get_available_interfaces_detailed",
    "LiveCaptureAuthorization",
    "CaptureAuthorizationError",
    "CaptureResourceError",
    "live_authorization_gate",
    "probe_capture_readiness",
    "evaluate_resource_gate",
    # Flow Aggregation
    "RealtimeFlowAggregator",
    "CompletedFlow",
    # Temporal Windowing
    "TemporalWindowEngine",
    # Service & Config
    "LiveMonitoringService",
    "MonitoringConfig",
    "live_monitoring_service",
    # Events
    "MonitoringEvent",
    "MonitoringEventType",
]

