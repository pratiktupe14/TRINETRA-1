"""TRINETRA v2.0 Phase 7.0 Foundation Tests.

Covers endpoint schema validation, typed response action lifecycle, fail-closed
execution adapters, Guardian v2.0 policy checks, emergency stop, experimental
model isolation, protected artifact preservation, and v1.0 API compatibility.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from shield_rca.v2 import (
    AGENT_EXTENSION_REGISTRY,
    ActionLifecycleState,
    EndpointStateRecord,
    ExecutionMode,
    GuardianV2PolicyEngine,
    ResponseActionContract,
    ResponseActionType,
    RiskClassification,
    build_default_adapter_registry,
    export_endpoint_state_json_schema,
    validate_transition,
)
from shield_rca.v2.endpoint_schema import (
    CollectionPermissionStatus,
    DeviceIdentity,
    InstalledSoftwareMeta,
    ProcessMetadata,
    SecurityEventMeta,
)
from shield_rca.v2.execution_adapters import DefenderAntivirusAdapter, WindowsFirewallAdapter


def _make_action(**overrides) -> ResponseActionContract:
    base = {
        "incident_id": "INC-P70-TEST",
        "authorized_target": "lab-host-01",
        "action_type": ResponseActionType.FIREWALL_RULE_BLOCK,
        "supporting_evidence_refs": ["EV-001"],
        "reason": "Simulated policy test",
        "expected_outcome": "Target restricted in simulation only",
        "risk_classification": RiskClassification.HIGH,
        "approval_required": True,
        "execution_environment": "SIMULATION",
    }
    base.update(overrides)
    return ResponseActionContract(**base)


def test_endpoint_schema_valid_and_strictly_separated():
    rec = EndpointStateRecord(
        device_identity=DeviceIdentity(device_id="dev-001", hostname_hash="a1b2c3d4e5f6"),
        processes=[ProcessMetadata(pid=42, name="python.exe", cpu_pct=12.5, memory_mb=240.0)],
        permission_status=CollectionPermissionStatus.DENIED,
    )
    assert rec.network_280d_compatible is False
    assert rec.schema_version == "2.0.0"
    assert "permission_denied_all_collectors" in rec.missing_features
    schema = export_endpoint_state_json_schema()
    assert schema["x-network-280d-compatible"] is False


def test_endpoint_schema_rejects_invalid_evidence_and_version():
    with pytest.raises(ValidationError):
        EndpointStateRecord(
            schema_version="1.0.0",
            device_identity=DeviceIdentity(device_id="dev-001", hostname_hash="a1b2c3d4e5f6"),
        )
    with pytest.raises(ValidationError):
        ProcessMetadata(pid=-1, name="bad.exe")
    with pytest.raises(ValidationError):
        ProcessMetadata(pid=1, name="bad.exe", cpu_pct=150.0)


def test_action_lifecycle_fsm_and_tamper_detection():
    a = _make_action()
    a1 = a.transition_to(ActionLifecycleState.GUARDIAN_REVIEW)
    a2 = a1.transition_to(ActionLifecycleState.APPROVED)
    a3 = a2.transition_to(ActionLifecycleState.EXECUTING)
    a4 = a3.transition_to(ActionLifecycleState.VERIFYING)
    a5 = a4.transition_to(ActionLifecycleState.RESOLVED)
    assert a5.lifecycle_state == ActionLifecycleState.RESOLVED
    assert not validate_transition(ActionLifecycleState.PROPOSED, ActionLifecycleState.EXECUTING)
    with pytest.raises(ValueError):
        a.transition_to(ActionLifecycleState.RESOLVED)


def test_guardian_v2_enforces_approval_expiry_revocation_tamper_and_idempotency():
    g = GuardianV2PolicyEngine()
    g.register_authorized_target("lab-host-01")

    # Unauthorized target
    a_unauth = _make_action(authorized_target="unregistered-host")
    assert not g.evaluate(a_unauth, approval_present=True).allowed

    # Missing approval
    a_no_app = _make_action()
    assert not g.evaluate(a_no_app, approval_present=False).allowed

    # Expired approval
    a_exp = _make_action(expires_at=time.time() - 10.0)
    assert not g.evaluate(a_exp, approval_present=True).allowed
    assert not g.evaluate(_make_action(), approval_present=True, approval_expired=True).allowed

    # Revoked approval
    assert not g.evaluate(_make_action(), approval_present=True, approval_revoked=True).allowed

    # Modified plan hash
    a_tamper = _make_action().model_copy(update={"reason": "tampered reason"})
    assert not g.evaluate(a_tamper, approval_present=True).allowed

    # Valid approval succeeds once, duplicate idempotency blocked
    a_ok = _make_action(idempotency_key="IDEMP-UNIQUE-P70")
    assert g.evaluate(a_ok, approval_present=True).allowed
    assert not g.evaluate(a_ok, approval_present=True).allowed


def test_guardian_v2_blocks_host_mode_experimental_models_and_emergency_stop():
    g = GuardianV2PolicyEngine()
    g.register_authorized_target("lab-host-01")
    a = _make_action()

    # Host mode always blocked in Phase 7.0
    assert not g.evaluate(a, requested_mode=ExecutionMode.HUMAN_APPROVED_HOST, approval_present=True).allowed

    # Experimental model & uncertain evidence blocked
    assert not g.evaluate(a, approval_present=True, is_experimental_model=True).allowed
    assert not g.evaluate(a, approval_present=True, evidence_uncertain=True).allowed

    # Emergency stop & execution disable latches
    g.trigger_emergency_stop("Unit test emergency stop")
    assert g.is_execution_disabled()
    dec = g.evaluate(a, approval_present=True)
    assert not dec.allowed and "EMERGENCY_STOP" in dec.reason
    g.clear_emergency_stop()
    g.set_execution_disabled(True)
    assert not g.evaluate(a, approval_present=True).allowed


def test_adapters_read_only_discovery_simulation_rollback_and_fail_closed():
    reg = build_default_adapter_registry()
    caps = reg.list_capabilities()
    assert len(caps) == 8
    assert all(c["real_execution_enabled"] is False for c in caps)

    fw = WindowsFirewallAdapter()
    ok_res = fw.execute_simulation(_make_action())
    assert ok_res.success and ok_res.verified and ok_res.state_after["real_os_mutated"] is False
    rb_res = fw.rollback_simulation(ok_res)
    assert rb_res.success and rb_res.rolled_back and rb_res.state_after["applied"] is False

    # Unsupported action rejected
    av = DefenderAntivirusAdapter()
    bad_act = av.execute_simulation(_make_action(action_type=ResponseActionType.FIREWALL_RULE_BLOCK))
    assert not bad_act.success and bad_act.execution_mode == "REJECTED_FAIL_CLOSED"

    # Host-restricted execution rejected
    bad_env = fw.execute_simulation(_make_action(execution_environment="HOST_RESTRICTED"))
    assert not bad_env.success and bad_env.execution_mode == "REJECTED_FAIL_CLOSED"


def test_agent_extension_registry_and_protected_hashes_and_v1_api():
    assert len(AGENT_EXTENSION_REGISTRY) == 12
    assert all(r.implementation_status == "PLANNED_NOT_OPERATIONAL" for r in AGENT_EXTENSION_REGISTRY)

    manifest = json.loads(Path("docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json").read_text(encoding="utf-8"))
    for rel, info in manifest["protected_artifacts"].items():
        actual = hashlib.sha256(Path(rel).read_bytes()).hexdigest()
        assert actual == info["sha256"], f"Protected artifact changed: {rel}"

    from api.main import app
    with TestClient(app) as client:
        r = client.get("/api/v1/health")
        assert r.status_code == 200
        assert r.json()["safe_mode"] is True


def test_installed_software_minimization_timeout_permission_ood_and_audit():
    rec = EndpointStateRecord(
        device_identity=DeviceIdentity(device_id="dev-002", hostname_hash="f6e5d4c3b2a1"),
        installed_software=[InstalledSoftwareMeta(name="python", version="3.12.10", ecosystem="PYTHON")],
    )
    assert len(rec.installed_software) == 1
    with pytest.raises(ValidationError):
        SecurityEventMeta(event_id="E1", source="test", summary="leak password=hunter2")

    fw = WindowsFirewallAdapter()
    act_perm = _make_action(required_permissions=["FIREWALL_WRITE"])
    res_perm = fw.execute_simulation(act_perm, granted_permissions=set())
    assert not res_perm.success and "Missing required permissions" in (res_perm.error or "")

    res_to = fw.execute_simulation(_make_action(), timeout_s=0.0)
    assert not res_to.success and "timeout" in (res_to.error or "").lower()

    res_ok = fw.execute_simulation(_make_action())
    assert fw.verify_simulation(res_ok) is True

    g = GuardianV2PolicyEngine()
    g.register_authorized_target("lab-host-01")
    d_ood = g.evaluate(_make_action(), approval_present=True, ood_detected=True)
    assert not d_ood.allowed and "ood_evidence_blocked" in d_ood.reason
    assert len(g.get_audit_log()) == 1
