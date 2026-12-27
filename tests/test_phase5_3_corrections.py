"""Phase 5.3 regression tests verifying functional defect resolutions:
1. WebSocket ticket & header authentication compatibility when TRINETRA_LOCAL_AUTH_TOKEN is configured.
2. Consistent HTTP 410 Gone responses for expired approvals on both /approve and /execute.
3. ActionSafety (GUARDED) and AttackStage alias reconciliation without weakening validation.
"""

from __future__ import annotations

import time
import uuid

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.security import get_or_create_local_operator_token
from shield_rca.incident_approval_store import (
    ApprovalStatus,
    IncidentStatus,
    incident_approval_store,
)
from shield_rca.world_model.stage_mapper import AttackStage
from shield_rca.world_model.trigger_gate import (
    ActionSafety,
    AssetCriticality,
    PredictiveTriggerGate,
    TriggerDecisionType,
)


def test_websocket_auth_compatibility_with_local_token_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When TRINETRA_LOCAL_AUTH_TOKEN is set:
    - Unauthenticated /ws is rejected (security control preserved).
    - Header X-TRINETRA-Token connects cleanly.
    - Single-use ws_ticket from /api/v1/auth/operator-verify connects ONCE, rejects replay, and respects Origin.
    """
    token = "phase5-3-local-ws-token-99887766"
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", token)
    client = TestClient(app)

    # 1. Unauthenticated /ws MUST still be rejected
    with pytest.raises(Exception):
        with client.websocket_connect("/api/v1/monitor/ws", headers={"Origin": "http://127.0.0.1:4173"}):
            pass

    # 2. Direct header auth works synchronously (Python/CLI backwards compatibility)
    with client.websocket_connect(
        "/api/v1/monitor/ws",
        headers={"Origin": "http://127.0.0.1:4173", "X-TRINETRA-Token": token},
    ) as ws:
        hello = ws.receive_json()
        assert hello["event_type"] == "CLIENT_CONNECTED"

    # 3. Wrong token on /operator-verify is rejected HTTP 401
    r_bad = client.post("/api/v1/auth/operator-verify", headers={"X-TRINETRA-Token": "wrong-token"})
    assert r_bad.status_code == 401

    # 4. Valid token issues a single-use ws_ticket usable from browser WebSocket query param
    r_ok = client.post("/api/v1/auth/operator-verify", headers={"X-TRINETRA-Token": token})
    assert r_ok.status_code == 200
    body = r_ok.json()
    ticket = body.get("ws_ticket")
    assert isinstance(ticket, str) and len(ticket) >= 16

    with client.websocket_connect(
        f"/api/v1/monitor/ws?ticket={ticket}",
        headers={"Origin": "http://127.0.0.1:4173"},
    ) as ws:
        hello = ws.receive_json()
        assert hello["event_type"] == "CLIENT_CONNECTED"
        assert hello["data"]["safe_mode"] is True

    # 5. Replaying the consumed single-use ticket MUST be rejected
    with pytest.raises(Exception):
        with client.websocket_connect(
            f"/api/v1/monitor/ws?ticket={ticket}",
            headers={"Origin": "http://127.0.0.1:4173"},
        ):
            pass

    # 6. Valid ticket from disallowed Origin MUST still be rejected
    r_ok2 = client.post("/api/v1/auth/operator-verify", headers={"X-TRINETRA-Token": token})
    ticket2 = r_ok2.json()["ws_ticket"]
    with pytest.raises(Exception):
        with client.websocket_connect(
            f"/api/v1/monitor/ws?ticket={ticket2}",
            headers={"Origin": "https://evil.example"},
        ):
            pass


def test_expired_approval_returns_410_consistently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Expired approvals must consistently return HTTP 410 Gone on both /approve and /execute."""
    monkeypatch.delenv("TRINETRA_LOCAL_AUTH_TOKEN", raising=False)
    client = TestClient(app)
    tok = get_or_create_local_operator_token()
    headers = {"X-TRINETRA-Token": tok}

    def _create_expired_approval() -> tuple[str, str, str]:
        inc_id = f"INC-P53-EXP-{uuid.uuid4().hex[:6].upper()}"
        plan = [{"action": "RATE_LIMIT_IP", "target": "10.99.1.5", "status": "PENDING"}]
        inc = incident_approval_store.create_incident(
            incident_id=inc_id,
            title="Expired Approval Test P5.3",
            severity="HIGH",
            target_ip="10.99.1.5",
            risk_score=0.87,
            status=IncidentStatus.PENDING_APPROVAL,
        )
        inc.remediation_plan = list(plan)
        incident_approval_store.db.upsert_incident(inc.to_dict(), dedup_key=inc.dedup_key, source_session="test_p53")
        app_rec = incident_approval_store.create_approval_request(
            incident_id=inc_id,
            remediation_plan=plan,
            rollback_plan=[],
            risk_score=0.87,
            predicted_stage="IMPACT",
            target_ip="10.99.1.5",
            guardian_assessment={"approved_for_pipeline": True},
            reasons=["High rate"],
            blocking_reasons=[],
            ttl_seconds=-30.0,
        )
        return inc_id, app_rec.id, app_rec.plan_hash

    # Case A: /execute on expired pending approval -> HTTP 410 (not 409)
    inc_a, app_a, hash_a = _create_expired_approval()
    # Auth check still runs before handler (HTTP 401 without token)
    assert client.post(f"/api/v1/approvals/{app_a}/execute", json={"operator_id": "op1", "submitted_plan_hash": hash_a}).status_code == 401
    r_exec = client.post(
        f"/api/v1/approvals/{app_a}/execute",
        headers=headers,
        json={"operator_id": "op1", "submitted_plan_hash": hash_a},
    )
    assert r_exec.status_code == 410
    assert incident_approval_store.get_approval(app_a).status == ApprovalStatus.EXPIRED
    assert incident_approval_store.get_incident(inc_a).status == IncidentStatus.APPROVAL_EXPIRED

    # Case B: Subsequent /execute after status already transitioned to EXPIRED -> still HTTP 410
    r_exec2 = client.post(
        f"/api/v1/approvals/{app_a}/execute",
        headers=headers,
        json={"operator_id": "op1", "submitted_plan_hash": hash_a},
    )
    assert r_exec2.status_code == 410

    # Case C: /approve on expired approval -> HTTP 410 + APPROVAL_EXPIRED
    inc_b, app_b, hash_b = _create_expired_approval()
    r_app = client.post(
        f"/api/v1/approvals/{app_b}/approve",
        headers=headers,
        json={"operator_id": "op1", "submitted_plan_hash": hash_b},
    )
    assert r_app.status_code == 410
    assert incident_approval_store.get_incident(inc_b).status == IncidentStatus.APPROVAL_EXPIRED


def test_action_safety_guarded_and_attack_stage_aliases(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TriggerGate and predictive API models must handle GUARDED and CyberHeal stage aliases safely."""
    monkeypatch.delenv("TRINETRA_LOCAL_AUTH_TOKEN", raising=False)
    gate = PredictiveTriggerGate()

    # 1. GUARDED safety NEVER auto-triggers; escalates cleanly to HUMAN_REVIEW
    dec_guarded = gate.evaluate(
        risk_score=0.90,
        confidence=0.95,
        evidence_strength=0.90,
        asset_criticality="LOW",
        action_safety="GUARDED",
        predicted_stage="RECON_OR_SCAN",
    )
    assert dec_guarded.decision == TriggerDecisionType.HUMAN_REVIEW
    assert dec_guarded.action_safety == ActionSafety.GUARDED
    assert dec_guarded.predicted_stage == AttackStage.RECONNAISSANCE

    # 2. EXPLOITATION maps safely to UNKNOWN (blocked from AUTO_TRIGGER -> HUMAN_REVIEW)
    dec_exp = gate.evaluate(
        risk_score=0.88,
        confidence=0.92,
        evidence_strength=0.88,
        asset_criticality=AssetCriticality.LOW,
        action_safety=ActionSafety.SAFE,
        predicted_stage="EXPLOITATION",
    )
    assert dec_exp.predicted_stage == AttackStage.UNKNOWN
    assert dec_exp.decision == TriggerDecisionType.HUMAN_REVIEW

    # 3. Unsupported host-internal stage and invalid action safety still raise ValueError
    with pytest.raises(ValueError, match="Invalid predicted_stage"):
        gate.evaluate(risk_score=0.8, predicted_stage="Privilege Escalation")
    with pytest.raises(ValueError, match="Invalid action_safety"):
        gate.evaluate(risk_score=0.8, action_safety="BYPASS_ALL")

    # 4. API endpoints /trigger, /flow, /state accept GUARDED & CyberHeal stages cleanly
    client = TestClient(app)
    r_trig = client.post(
        "/api/v1/predict/trigger",
        json={
            "risk_score": 0.86,
            "confidence": 0.90,
            "evidence_strength": 0.85,
            "asset_criticality": "high",
            "action_safety": "guarded",
            "predicted_stage": "exploitation",
            "target_ip": "10.50.3.10",
        },
    )
    assert r_trig.status_code == 200
    assert r_trig.json()["trigger_decision"]["decision"] == "HUMAN_REVIEW"
    assert r_trig.json()["trigger_decision"]["predicted_stage"] == "UNKNOWN"

    r_flow = client.post(
        "/api/v1/predict/flow?horizons=1",
        json={"flow_features": [0.0] * 78, "action_safety": "GUARDED", "asset_criticality": "MEDIUM"},
    )
    assert r_flow.status_code == 200

    # Invalid stage / safety rejected cleanly at Pydantic validation boundary (422)
    r_bad = client.post(
        "/api/v1/predict/trigger",
        json={"risk_score": 0.8, "action_safety": "INVALID_TIER", "predicted_stage": "Persistence"},
    )
    assert r_bad.status_code == 422
