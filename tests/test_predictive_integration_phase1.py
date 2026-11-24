"""Comprehensive Phase 1 Integration Tests: Predictive Engine & FastAPI.

Tests:
1. Realistic PCAP and CSV fixtures end-to-end.
2. Successful inference across all supported forecast horizons (k in {1, 3, 5}).
3. Single flow and direct state vector predictive analysis.
4. Granular endpoints (/forecast, /risk, /stage, /explain, /trigger).
5. Validation: unsupported file types, empty files, corrupted PCAP/CSV.
6. Validation: invalid feature dimensions and non-finite values.
7. Missing model checkpoint handling (HTTP 503 / MissingModelCheckpointError).
8. Trigger gate decisions and incident handoff (NO_TRIGGER, HUMAN_REVIEW, AUTO_TRIGGER).
9. Strict offline execution without external network / cloud calls.
10. Production weights immutability verification (SHA-256 invariant).
"""

from __future__ import annotations

import hashlib
import io
import socket
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app
from shield_rca.network_state.state_schema import STATE_FEATURE_DIM
from shield_rca.telemetry.dataset_builder import DatasetBuilder
from shield_rca.telemetry.feature_schema import CANONICAL_FEATURE_DIM
from shield_rca.world_model.service import (
    CorruptedTelemetryError,
    InsufficientTelemetryError,
    InvalidStateDimensionError,
    MissingModelCheckpointError,
    PredictiveService,
    UnsupportedTelemetryFormatError,
    predictive_service,
)
from tests.fixtures.generate_test_pcap import create_synthetic_pcap

PROD_CHECKPOINT_SHA256 = (
    "78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4"
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def client() -> TestClient:
    """FastAPI TestClient instance."""
    return TestClient(app)


@pytest.fixture(scope="module")
def realistic_pcap_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Fixture providing a deterministic, multi-flow synthetic PCAP."""
    pcap_dir = tmp_path_factory.mktemp("pcap_fixtures")
    pcap_file = pcap_dir / "test_session.pcap"
    create_synthetic_pcap(pcap_file)
    return pcap_file


@pytest.fixture(scope="module")
def realistic_csv_path(
    realistic_pcap_path: Path, tmp_path_factory: pytest.TempPathFactory
) -> Path:
    """Fixture providing a normalized flow CSV derived from real flow extraction."""
    builder = DatasetBuilder(window_size=20, min_points_per_window=1)
    df = builder.from_pcap(realistic_pcap_path)
    csv_dir = tmp_path_factory.mktemp("csv_fixtures")
    csv_file = csv_dir / "flows.csv"
    df.to_csv(csv_file, index=False)
    return csv_file


@pytest.fixture(scope="module")
def valid_state_vector() -> list[float]:
    """Deterministic 280-D network state vector."""
    rng = np.random.RandomState(42)
    return (rng.randn(STATE_FEATURE_DIM).astype(np.float32) * 0.05).tolist()


@pytest.fixture(scope="module")
def valid_flow_features() -> list[float]:
    """Deterministic 78-D canonical NetFlow feature vector."""
    rng = np.random.RandomState(42)
    return (np.abs(rng.randn(CANONICAL_FEATURE_DIM).astype(np.float32))).tolist()


# ---------------------------------------------------------------------------
# Test Cases: Endpoint Operations
# ---------------------------------------------------------------------------


def test_model_info_endpoint(client: TestClient) -> None:
    """Verify /api/v1/predict/model-info returns accurate architecture metadata."""
    resp = client.get("/api/v1/predict/model-info")
    assert resp.status_code == 200
    data = resp.json()

    assert data["model_type"] == "StateResidualDynamicsModel"
    assert data["state_feature_dim"] == 280
    assert data["canonical_flow_feature_dim"] == 78
    assert data["checkpoint_exists"] is True
    assert data["sha256"] == PROD_CHECKPOINT_SHA256
    assert data["supported_horizons"] == [1, 3, 5]
    assert data["safe_mode"] is True


def test_pcap_upload_predictive_analysis(
    client: TestClient, realistic_pcap_path: Path
) -> None:
    """Verify PCAP upload runs full 8-stage pipeline and produces un-fabricated results."""
    with open(realistic_pcap_path, "rb") as f:
        resp = client.post(
            "/api/v1/predict/pcap?horizons=1,3,5&delta_t=1.0&asset_criticality=HIGH&action_safety=SAFE",
            files={"file": ("capture.pcap", f, "application/vnd.tcpdump.pcap")},
        )

    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "SUCCESS"
    assert data["model_identity"]["model_type"] == "StateResidualDynamicsModel"
    assert data["model_identity"]["sha256"] == PROD_CHECKPOINT_SHA256
    assert data["source_summary"]["source_type"] == "PCAP"
    assert data["source_summary"]["total_flows"] == 4
    assert data["source_summary"]["total_windows"] >= 1
    assert data["current_state_summary"]["dimension"] == 280
    assert data["current_state_summary"]["norm"] > 0.0

    # Multi-horizon trajectory checks
    assert len(data["forecast_horizons"]) == 3
    horizons = [item["horizon"] for item in data["forecast_horizons"]]
    assert horizons == [1, 3, 5]

    for item in data["forecast_horizons"]:
        # Forecast norms
        assert item["predicted_state_norm"] > 0.0
        # Risk estimate
        risk = item["risk_estimate"]
        assert 0.0 <= risk["risk_score"] <= 1.0
        assert 0.0 <= risk["infiltration_score"] <= 1.0
        assert risk["state_change"]["total_l1_drift"] >= 0.0
        # Stage mapper
        stage = item["attack_stage"]
        assert stage["stage"] in ["NORMAL", "RECONNAISSANCE", "INITIAL_ACCESS", "INFILTRATION", "IMPACT", "UNKNOWN"]
        assert stage["mitre_technique"] is None  # Honest: never fabricated
        # Explainability
        expl = item["explanation"]
        assert expl["explanation_method"] == "State Delta Attribution"
        assert len(expl["top_features"]) == 5
        assert len(expl["group_attributions"]) == 5

    # Trajectory summary
    assert data["trajectory_summary"] is not None
    assert 0.0 <= data["trajectory_summary"]["aggregate_risk"] <= 1.0
    assert data["trajectory_summary"]["peak_horizon"] in [1, 3, 5]

    # Trigger decision & incident handoff
    assert data["trigger_decision"]["decision"] in ["NO_TRIGGER", "HUMAN_REVIEW", "AUTO_TRIGGER"]
    assert data["incident_handoff"]["status"] in ["SUPPRESSED", "ESCALATED_HUMAN_REVIEW", "AUTO_TRIGGERED"]
    assert "TRACE-INC-PRED-" in data["incident_handoff"]["trace_id"]


def test_csv_upload_predictive_analysis(
    client: TestClient, realistic_csv_path: Path
) -> None:
    """Verify NetFlow CSV upload runs full pipeline with multi-horizon evaluation."""
    with open(realistic_csv_path, "rb") as f:
        resp = client.post(
            "/api/v1/predict/csv?horizons=1,3&delta_t=2.0",
            files={"file": ("flows.csv", f, "text/csv")},
        )

    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "SUCCESS"
    assert data["source_summary"]["source_type"] == "CSV"
    assert data["source_summary"]["total_flows"] == 4
    assert len(data["forecast_horizons"]) == 2
    assert [item["horizon"] for item in data["forecast_horizons"]] == [1, 3]


def test_direct_state_prediction(
    client: TestClient, valid_state_vector: list[float]
) -> None:
    """Verify /api/v1/predict/state runs directly from 280-D vector."""
    payload = {
        "state_vector": valid_state_vector,
        "horizons": [1, 3, 5],
        "delta_t": 1.0,
        "asset_criticality": "MEDIUM",
        "action_safety": "SAFE",
        "top_k": 3,
    }
    resp = client.post("/api/v1/predict/state", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "SUCCESS"
    assert data["source_summary"]["source_type"] == "DIRECT_STATE"
    assert len(data["forecast_horizons"]) == 3
    # Top-K constraint obeyed
    assert len(data["forecast_horizons"][0]["explanation"]["top_features"]) == 3


def test_single_flow_prediction(
    client: TestClient, valid_flow_features: list[float]
) -> None:
    """Verify /api/v1/predict/flow encodes 78-D flow into state and forecasts future."""
    payload = {
        "flow_features": valid_flow_features,
        "horizons": [1],
        "delta_t": 1.0,
    }
    resp = client.post("/api/v1/predict/flow", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "SUCCESS"
    assert data["source_summary"]["source_type"] == "SINGLE_FLOW"
    assert len(data["forecast_horizons"]) == 1
    assert data["forecast_horizons"][0]["horizon"] == 1


def test_all_supported_forecast_horizons(
    client: TestClient, valid_state_vector: list[float]
) -> None:
    """Verify individual horizons k=1, k=3, and k=5 produce strictly valid outputs."""
    for k in [1, 3, 5]:
        payload = {
            "state_vector": valid_state_vector,
            "horizons": [k],
            "delta_t": 1.0,
        }
        resp = client.post("/api/v1/predict/state", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        item = data["forecast_horizons"][0]
        assert item["horizon"] == k
        assert item["delta_t"] == float(k)
        assert 0.0 <= item["risk_estimate"]["risk_score"] <= 1.0


def test_granular_step_endpoints(
    client: TestClient, valid_state_vector: list[float]
) -> None:
    """Verify granular endpoints (/forecast, /risk, /stage, /explain, /trigger)."""
    # 1. /forecast
    fc_resp = client.post(
        "/api/v1/predict/forecast",
        json={"current_state": valid_state_vector, "horizon": 3, "delta_t": 3.0},
    )
    assert fc_resp.status_code == 200
    fc_data = fc_resp.json()
    assert fc_data["horizon"] == 3
    assert len(fc_data["predicted_state"]) == 280
    assert len(fc_data["predicted_delta"]) == 280
    pred_s = fc_data["predicted_state"]

    # 2. /risk
    risk_resp = client.post(
        "/api/v1/predict/risk",
        json={
            "current_state": valid_state_vector,
            "predicted_state": pred_s,
            "horizon": 3,
        },
    )
    assert risk_resp.status_code == 200
    risk_data = risk_resp.json()
    assert 0.0 <= risk_data["risk_score"] <= 1.0
    assert 0.0 <= risk_data["infiltration_score"] <= 1.0

    # 3. /stage
    stage_resp = client.post(
        "/api/v1/predict/stage",
        json={
            "current_state": valid_state_vector,
            "predicted_state": pred_s,
            "horizon": 3,
            "risk_score": risk_data["risk_score"],
        },
    )
    assert stage_resp.status_code == 200
    stage_data = stage_resp.json()
    assert stage_data["stage"] in ["NORMAL", "RECONNAISSANCE", "INITIAL_ACCESS", "INFILTRATION", "IMPACT", "UNKNOWN"]
    assert stage_data["mitre_technique"] is None

    # 4. /explain
    expl_resp = client.post(
        "/api/v1/predict/explain",
        json={
            "current_state": valid_state_vector,
            "predicted_state": pred_s,
            "horizon": 3,
            "top_k": 4,
        },
    )
    assert expl_resp.status_code == 200
    expl_data = expl_resp.json()
    assert expl_data["explanation_method"] == "State Delta Attribution"
    assert len(expl_data["top_features"]) == 4

    # 5. /trigger
    trig_resp = client.post(
        "/api/v1/predict/trigger",
        json={
            "risk_score": 0.88,
            "confidence": 0.95,
            "asset_criticality": "HIGH",
            "action_safety": "SAFE",
            "predicted_stage": "IMPACT",
            "target_ip": "10.0.0.99",
        },
    )
    assert trig_resp.status_code == 200
    trig_data = trig_resp.json()
    assert trig_data["trigger_decision"]["decision"] == "HUMAN_REVIEW"
    assert trig_data["incident_handoff"]["status"] == "ESCALATED_HUMAN_REVIEW"


# ---------------------------------------------------------------------------
# Test Cases: Input & Model Validation
# ---------------------------------------------------------------------------


def test_validation_unsupported_file_types(client: TestClient) -> None:
    """Verify rejection of non-PCAP and non-CSV files with HTTP 400."""
    # PCAP endpoint with .txt
    resp_pcap = client.post(
        "/api/v1/predict/pcap",
        files={"file": ("malware.txt", b"random content", "text/plain")},
    )
    assert resp_pcap.status_code == 400
    assert "UnsupportedTelemetryFormat" in resp_pcap.json()["detail"]["error"]

    # CSV endpoint with .json
    resp_csv = client.post(
        "/api/v1/predict/csv",
        files={"file": ("flows.json", b'{"key": "value"}', "application/json")},
    )
    assert resp_csv.status_code == 400
    assert "UnsupportedTelemetryFormat" in resp_csv.json()["detail"]["error"]


def test_validation_empty_files(client: TestClient) -> None:
    """Verify rejection of empty files (0 bytes) with HTTP 400."""
    resp_empty_pcap = client.post(
        "/api/v1/predict/pcap",
        files={"file": ("empty.pcap", b"", "application/octet-stream")},
    )
    assert resp_empty_pcap.status_code == 400
    assert "EmptyFileError" in resp_empty_pcap.json()["detail"]["error"]

    resp_empty_csv = client.post(
        "/api/v1/predict/csv",
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert resp_empty_csv.status_code == 400
    assert "EmptyFileError" in resp_empty_csv.json()["detail"]["error"]


def test_validation_corrupted_pcap(client: TestClient) -> None:
    """Verify rejection of corrupted PCAP bytes with HTTP 422."""
    garbled_bytes = b"CORRUPTED_NOT_A_VALID_PCAP_STREAM_0123456789" * 10
    resp = client.post(
        "/api/v1/predict/pcap",
        files={"file": ("corrupt.pcap", garbled_bytes, "application/octet-stream")},
    )
    assert resp.status_code == 422
    assert "CorruptedTelemetry" in resp.json()["detail"]["error"]


def test_validation_corrupted_csv(client: TestClient) -> None:
    """Verify rejection of malformed/empty CSV content with HTTP 422."""
    # CSV with insufficient columns / completely broken structure
    broken_csv = b"col1,col2\n1,2\n3,4\n"
    resp = client.post(
        "/api/v1/predict/csv",
        files={"file": ("bad_schema.csv", broken_csv, "text/csv")},
    )
    # Reconstructed 0 canonical flows -> InsufficientTelemetry
    assert resp.status_code in [400, 422]


def test_validation_invalid_state_dimension(client: TestClient) -> None:
    """Verify rejection of invalid state vector lengths with HTTP 422."""
    # Short state vector (100 elements instead of 280)
    resp = client.post(
        "/api/v1/predict/state",
        json={"state_vector": [0.1] * 100},
    )
    assert resp.status_code == 422


def test_validation_invalid_flow_dimension(client: TestClient) -> None:
    """Verify rejection of invalid flow feature dimensions with HTTP 422."""
    # 50 features instead of 78
    resp = client.post(
        "/api/v1/predict/flow",
        json={"flow_features": [0.5] * 50},
    )
    assert resp.status_code == 422


def test_missing_model_checkpoint_error(tmp_path: Path) -> None:
    """Verify structured error handling when World Model checkpoint is missing."""
    empty_dir = tmp_path / "no_model"
    empty_dir.mkdir()

    service = PredictiveService(model_dir=empty_dir)
    info = service.get_model_info()
    assert info["checkpoint_exists"] is False
    assert info["sha256"] is None

    # Inference execution must raise MissingModelCheckpointError
    with pytest.raises(MissingModelCheckpointError) as exc_info:
        service.execute_from_state(np.zeros(280, dtype=np.float32))

    assert "checkpoint not found" in str(exc_info.value).lower()


# ---------------------------------------------------------------------------
# Test Cases: Trigger Gate & Incident Handoff Lifecycle
# ---------------------------------------------------------------------------


def test_trigger_gate_decisions_and_incident_handoff() -> None:
    """Verify decision policies: NO_TRIGGER, HUMAN_REVIEW, and AUTO_TRIGGER."""
    from shield_rca.world_model.trigger_gate import (
        ActionSafety,
        AssetCriticality,
        PredictiveTriggerGate,
        TriggerDecisionType,
    )
    from shield_rca.predictive_integration import (
        PredictiveHandoffStatus,
        PredictiveIncidentAdapter,
    )

    gate = PredictiveTriggerGate()
    adapter = PredictiveIncidentAdapter(default_target_ip="10.0.0.15")

    # Case 1: Low risk -> NO_TRIGGER -> SUPPRESSED
    dec_low = gate.evaluate(
        risk_score=0.08,
        confidence=0.85,
        asset_criticality=AssetCriticality.LOW,
        action_safety=ActionSafety.SAFE,
        predicted_stage="NORMAL",
    )
    assert dec_low.decision == TriggerDecisionType.NO_TRIGGER
    res_low = adapter.process_trigger_decision(dec_low)
    assert res_low.status == PredictiveHandoffStatus.SUPPRESSED
    assert res_low.agent_state is None

    # Case 2: High risk + restricted action -> HUMAN_REVIEW -> ESCALATED_HUMAN_REVIEW
    dec_review = gate.evaluate(
        risk_score=0.85,
        confidence=0.90,
        asset_criticality=AssetCriticality.HIGH,
        action_safety=ActionSafety.RESTRICTED,
        predicted_stage="IMPACT",
    )
    assert dec_review.decision == TriggerDecisionType.HUMAN_REVIEW
    res_review = adapter.process_trigger_decision(dec_review)
    assert res_review.status == PredictiveHandoffStatus.ESCALATED_HUMAN_REVIEW
    assert res_review.review_payload is not None
    assert res_review.review_payload.incident_id.startswith("INC-PRED-")

    # Case 3: High risk + safe action + high confidence + medium criticality -> AUTO_TRIGGER -> AUTO_TRIGGERED
    dec_auto = gate.evaluate(
        risk_score=0.92,
        confidence=0.95,
        evidence_strength=0.90,
        asset_criticality=AssetCriticality.MEDIUM,
        action_safety=ActionSafety.SAFE,
        predicted_stage="IMPACT",
    )
    assert dec_auto.decision == TriggerDecisionType.AUTO_TRIGGER
    res_auto = adapter.process_trigger_decision(dec_auto)
    assert res_auto.status == PredictiveHandoffStatus.AUTO_TRIGGERED
    assert res_auto.agent_state is not None
    assert res_auto.agent_state.incident_id.startswith("INC-PRED-")


# ---------------------------------------------------------------------------
# Test Cases: Offline Execution & Weight Protection
# ---------------------------------------------------------------------------


def test_offline_execution_no_cloud_dependencies(
    realistic_pcap_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify that entire predictive pipeline executes strictly offline with no socket calls."""
    # Intercept socket connections to guarantee zero external calls
    def guard_socket(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("External network connection attempted in offline mode!")

    monkeypatch.setattr(socket, "socket", guard_socket)

    # Ingest and analyze without internet
    result = predictive_service.analyze_pcap(
        realistic_pcap_path,
        horizons=[1, 3],
        asset_criticality="MEDIUM",
        action_safety="SAFE",
    )
    assert result["status"] == "SUCCESS"
    assert result["source_summary"]["total_flows"] == 4


def test_production_weights_invariant_after_testing() -> None:
    """Verify that production checkpoint best_model.pt SHA-256 remains 100% invariant."""
    prod_path = Path("artifacts/world_model/best_model.pt")
    assert prod_path.exists(), "Production checkpoint must exist"

    current_sha256 = hashlib.sha256(prod_path.read_bytes()).hexdigest()
    assert current_sha256 == PROD_CHECKPOINT_SHA256, (
        f"Production checkpoint was modified! Expected {PROD_CHECKPOINT_SHA256}, got {current_sha256}"
    )
