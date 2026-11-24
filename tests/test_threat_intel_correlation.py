"""Unit and Integration Tests for TRINETRA Threat Intelligence & Multi-Signal Correlation (Phase 3.0).

Tests:
1. Single-signal vs multi-signal corroboration (Base-Rate Fallacy resolution).
2. Conflicting / contradictory signals (Maintenance window alert suppression).
3. Missing signal handling (Explicit UNAVAILABLE / UNKNOWN statuses).
4. Stale / expired IOC handling (TTL expiration check).
5. Event grouping, case management, and correlation sliding windows.
6. Target isolation and boundary separation across distinct IPs.
7. Robustness against malformed inputs and duplicate event floods.
8. FastAPI correlation endpoints (/api/v1/correlation/*) contract compliance.
"""

import time
import pytest
from fastapi.testclient import TestClient

from configs.api.main import app
from shield_rca.threat_intel import (
    AssessmentCategory,
    AssetContextAdapter,
    AssetContextStore,
    AssetCriticality,
    AssetRecord,
    AssetRole,
    IndicatorType,
    MaintenanceWindow,
    MultiSignalCorrelationEngine,
    NetworkBehaviourAdapter,
    RecommendedAction,
    SentinelSignalAdapter,
    SeverityLevel,
    SignalEvidence,
    SignalStatus,
    SignalType,
    TemporalProgressionAdapter,
    ThreatIndicator,
    ThreatIntelSignalAdapter,
    ThreatIntelStore,
    WorldModelSignalAdapter,
    asset_context_store,
    correlation_engine,
    cyberheal_bridge,
    threat_intel_store,
)


@pytest.fixture
def clean_engine():
    """Provides an isolated MultiSignalCorrelationEngine instance."""
    engine = MultiSignalCorrelationEngine(
        correlation_window_seconds=60.0,
        min_corroborating_for_suspicious=2,
        min_corroborating_for_high_threat=3,
        ioc_confidence_threshold=0.80,
    )
    return engine


@pytest.fixture
def test_client():
    """FastAPI TestClient fixture."""
    return TestClient(app)


# ===========================================================================
# 1. Base-Rate Fallacy Resolution & Signal Corroboration Tests
# ===========================================================================

def test_single_signal_observation_only(clean_engine):
    """World Model residual spike alone must produce OBSERVATION, NOT an alert."""
    assessment = clean_engine.correlate_event(
        target_ip="10.0.0.15",
        horizon_residuals={1: 0.65, 3: 0.70, 5: 0.85},
        aggregate_residual=0.75,  # High residual spike!
        sentinel_detected=False,  # Quiescent Sentinel
        syn_ack_ratio=1.0,        # Normal network
        flows_per_sec=5.0,        # Normal rate
    )

    assert assessment.category == AssessmentCategory.OBSERVATION
    assert assessment.recommended_action == RecommendedAction.LOG_OBSERVATION
    assert len(assessment.corroborating_signals) == 1
    assert SignalType.SIGNAL_A_WORLD_MODEL.value in assessment.corroborating_signals
    assert "Uncorroborated single-signal trigger" in assessment.detailed_reasons[0]


def test_two_signals_yields_suspicious(clean_engine):
    """Two independent signals (World Model + Network Behaviour) yields SUSPICIOUS."""
    assessment = clean_engine.correlate_event(
        target_ip="10.0.0.20",
        horizon_residuals={1: 0.55, 3: 0.60, 5: 0.70},
        aggregate_residual=0.62,
        sentinel_detected=False,
        syn_ack_ratio=8.5,        # Severe SYN/ACK imbalance!
        flows_per_sec=120.0,      # High burst!
    )

    assert assessment.category == AssessmentCategory.SUSPICIOUS
    assert assessment.recommended_action == RecommendedAction.FLAG_INVESTIGATION
    assert len(assessment.corroborating_signals) >= 2
    assert SignalType.SIGNAL_A_WORLD_MODEL.value in assessment.corroborating_signals
    assert SignalType.SIGNAL_D_NETWORK_BEHAVIOUR.value in assessment.corroborating_signals


def test_three_signals_yields_high_confidence_threat(clean_engine):
    """Three independent corroborating signals yield HIGH_CONFIDENCE_THREAT."""
    assessment = clean_engine.correlate_event(
        target_ip="10.0.0.25",
        horizon_residuals={1: 0.60, 3: 0.75, 5: 0.90},
        aggregate_residual=0.80,
        sentinel_detected=True,
        sentinel_rule_id="RULE-C2-IRC",
        sentinel_signature="Ares Botnet C2 Beacon",
        sentinel_confidence=0.88,
        syn_ack_ratio=6.0,
        flows_per_sec=80.0,
    )

    assert assessment.category == AssessmentCategory.HIGH_CONFIDENCE_THREAT
    assert assessment.recommended_action == RecommendedAction.REQUEST_HUMAN_APPROVAL
    assert len(assessment.corroborating_signals) >= 3
    assert assessment.composite_threat_score >= 0.70


def test_threat_intel_ioc_hit_with_predictive_escalation(clean_engine):
    """Threat Intel IOC match + World Model predictive residual triggers HIGH_CONFIDENCE_THREAT."""
    # Seed a known test IOC
    threat_intel_store.add_indicator(
        ThreatIndicator(
            value="198.51.100.99",
            indicator_type=IndicatorType.IP,
            source="TEST_FEED",
            confidence=0.92,
            tags=["c2", "botnet"],
        )
    )

    assessment = clean_engine.correlate_event(
        target_ip="198.51.100.99",
        horizon_residuals={1: 0.50, 3: 0.65, 5: 0.80},
        aggregate_residual=0.65,
    )

    assert assessment.category == AssessmentCategory.HIGH_CONFIDENCE_THREAT
    assert assessment.recommended_action == RecommendedAction.REQUEST_HUMAN_APPROVAL
    assert SignalType.SIGNAL_E_THREAT_INTEL.value in assessment.corroborating_signals


# ===========================================================================
# 2. Conflicting & Contradictory Evidence Tests
# ===========================================================================

def test_maintenance_window_alert_suppression(clean_engine):
    """Active maintenance window must suppress threat alerts (contradicts_threat=True)."""
    now = time.time()
    # Register an asset currently in maintenance
    test_asset = AssetRecord(
        ip="192.168.99.10",
        hostname="maint-host-test",
        criticality=AssetCriticality.HIGH,
        role=AssetRole.DATABASE,
        maintenance_windows=[
            MaintenanceWindow(
                window_id="MAINT-TEST-01",
                start_time=now - 600,
                end_time=now + 3600,
                reason="Load stress test and kernel patching",
                approved_by="DevOps Admin",
            )
        ],
    )
    asset_context_store.register_asset(test_asset)

    # Trigger severe anomaly on this asset
    assessment = clean_engine.correlate_event(
        target_ip="192.168.99.10",
        horizon_residuals={1: 0.90, 3: 0.95, 5: 0.99},
        aggregate_residual=0.95,
        syn_ack_ratio=15.0,
        flows_per_sec=500.0,
    )

    # Must be categorized as INSUFFICIENT_EVIDENCE / SUPPRESS_MAINTENANCE
    assert assessment.category == AssessmentCategory.INSUFFICIENT_EVIDENCE
    assert assessment.recommended_action == RecommendedAction.SUPPRESS_MAINTENANCE
    assert SignalType.SIGNAL_F_ASSET_CONTEXT.value in assessment.contradicting_signals
    assert "Maintenance suppression" in assessment.detailed_reasons[0]


# ===========================================================================
# 3. Missing Signals & Stale IOC Tests
# ===========================================================================

def test_missing_signals_reported_explicitly(clean_engine):
    """Missing signals are marked UNAVAILABLE / UNKNOWN, not hallucinated."""
    assessment = clean_engine.correlate_event(
        target_ip="172.31.250.250",  # Unregistered IP, zero telemetry passed
    )

    assert assessment.category == AssessmentCategory.NORMAL or assessment.category == AssessmentCategory.INSUFFICIENT_EVIDENCE
    assert SignalType.SIGNAL_F_ASSET_CONTEXT.value in assessment.missing_signals
    assert SignalType.SIGNAL_A_WORLD_MODEL.value in assessment.missing_signals
    assert SignalType.SIGNAL_D_NETWORK_BEHAVIOUR.value in assessment.missing_signals


def test_stale_expired_ioc_not_matched():
    """Expired threat intelligence indicator does not trigger a hit."""
    now = time.time()
    store = ThreatIntelStore()
    expired_ioc = ThreatIndicator(
        value="203.0.113.88",
        indicator_type=IndicatorType.IP,
        source="EXPIRED_FEED",
        confidence=0.95,
        created_at=now - 7200,
        expires_at=now - 3600,  # Expired 1 hour ago
    )
    store.add_indicator(expired_ioc)

    adapter = ThreatIntelSignalAdapter(store)
    evidence = adapter.evaluate("203.0.113.88", timestamp=now)

    assert not evidence.is_anomalous
    assert evidence.severity == SeverityLevel.NONE


# ===========================================================================
# 4. Temporal Progression & Case Grouping Tests
# ===========================================================================

def test_temporal_persistence_tracking(clean_engine):
    """Consecutive anomalies over sliding window trigger Signal C persistence."""
    target_ip = "10.10.10.55"
    now = time.time()

    # Step 1: 1st anomalous window
    a1 = clean_engine.correlate_event(target_ip=target_ip, aggregate_residual=0.45, timestamp=now)
    assert a1.signals[SignalType.SIGNAL_C_TEMPORAL_PROGRESSION.value]["details"]["consecutive_anomalies"] == 1

    # Step 2: 2nd anomalous window
    a2 = clean_engine.correlate_event(target_ip=target_ip, aggregate_residual=0.55, timestamp=now + 5)
    assert a2.signals[SignalType.SIGNAL_C_TEMPORAL_PROGRESSION.value]["details"]["consecutive_anomalies"] == 2

    # Step 3: 3rd anomalous window -> persistent threshold reached
    a3 = clean_engine.correlate_event(target_ip=target_ip, aggregate_residual=0.60, timestamp=now + 10)
    sig_c = a3.signals[SignalType.SIGNAL_C_TEMPORAL_PROGRESSION.value]
    assert sig_c["details"]["is_persistent"] is True
    assert sig_c["is_anomalous"] is True


def test_case_management_and_event_grouping(clean_engine):
    """Events for the same target IP are grouped into the same ThreatCase."""
    clean_engine.reset()
    clean_engine.correlate_event(target_ip="10.20.30.40", aggregate_residual=0.30)
    clean_engine.correlate_event(target_ip="10.20.30.40", aggregate_residual=0.40)
    clean_engine.correlate_event(target_ip="10.20.30.40", aggregate_residual=0.50)

    cases = clean_engine.get_active_cases()
    assert len(cases) == 1
    case = cases[0]
    assert case.target_ip == "10.20.30.40"
    assert case.event_count == 3
    assert len(case.events) == 3


def test_target_isolation_across_distinct_ips(clean_engine):
    """Distinct target IPs maintain completely separate cases and histories."""
    clean_engine.reset()
    clean_engine.correlate_event(target_ip="192.168.1.1", aggregate_residual=0.30)
    clean_engine.correlate_event(target_ip="192.168.1.2", aggregate_residual=0.70)

    cases = clean_engine.get_active_cases()
    assert len(cases) == 2
    ips = {c.target_ip for c in cases}
    assert ips == {"192.168.1.1", "192.168.1.2"}


# ===========================================================================
# 5. Robustness & Input Sanitization Tests
# ===========================================================================

def test_robustness_against_malformed_inputs(clean_engine):
    """Engine does not crash on malformed observable values or missing fields."""
    res = clean_engine.correlate_event(
        target_ip="invalid_ip_format",
        target_port=-1,
        observable="weird:::data#@!",
        horizon_residuals={-1: 999.0},
    )
    assert res is not None
    assert res.target_ip == "invalid_ip_format"


def test_duplicate_flood_buffer_management(clean_engine):
    """Flood of duplicate events updates case event count and trims history to 50 max."""
    clean_engine.reset()
    for _ in range(75):
        clean_engine.correlate_event(target_ip="10.99.99.99", aggregate_residual=0.10)

    case = clean_engine.get_case(clean_engine.get_active_cases()[0].case_id)
    assert case.event_count == 75
    assert len(case.events) == 50  # Capped to 50 recent events to prevent unbounded memory growth


# ===========================================================================
# 6. FastAPI Correlation Route Contract Tests
# ===========================================================================

def test_api_health_endpoint(test_client):
    """GET /api/v1/correlation/health contract."""
    res = test_client.get("/api/v1/correlation/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "HEALTHY"
    assert data["engine_active"] is True
    assert data["safe_mode"] is True
    assert data["total_indicators"] >= 8


def test_api_signals_registry_endpoint(test_client):
    """GET /api/v1/correlation/signals contract."""
    res = test_client.get("/api/v1/correlation/signals")
    assert res.status_code == 200
    signals = res.json()
    assert len(signals) == 6
    signal_ids = [s["id"] for s in signals]
    assert signal_ids == ["SIGNAL_A", "SIGNAL_B", "SIGNAL_C", "SIGNAL_D", "SIGNAL_E", "SIGNAL_F"]


def test_api_analyze_endpoint(test_client):
    """POST /api/v1/correlation/analyze contract."""
    payload = {"target_ip": "192.168.10.15"}  # Seeded botnet victim host
    res = test_client.post("/api/v1/correlation/analyze", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "case_id" in data
    assert data["target_ip"] == "192.168.10.15"
    assert "category" in data
    assert "signals" in data
    assert "composite_threat_score" in data


def test_api_events_endpoint_and_case_retrieval(test_client):
    """POST /api/v1/correlation/events and GET /api/v1/correlation/cases contract."""
    event_payload = {
        "target_ip": "192.168.10.8",
        "target_port": 445,
        "protocol": "TCP",
        "aggregate_residual": 0.65,
        "sentinel_detected": True,
        "sentinel_rule_id": "RULE-INFILTRATION-SMB",
        "sentinel_confidence": 0.85,
        "syn_ack_ratio": 4.5,
    }
    res = test_client.post("/api/v1/correlation/events", json=event_payload)
    assert res.status_code == 200
    data = res.json()
    case_id = data["case_id"]

    # Verify case can be retrieved via /cases/{case_id}
    case_res = test_client.get(f"/api/v1/correlation/cases/{case_id}")
    assert case_res.status_code == 200
    case_data = case_res.json()
    assert case_data["case_id"] == case_id
    assert case_data["target_ip"] == "192.168.10.8"

