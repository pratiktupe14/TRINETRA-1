"""Phase 7.6 Automated Test Suite — Managed Endpoint Isolation & Containment."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "configs") not in sys.path:
    sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v2.containment import (
    ContainmentCategory,
    ContainmentProposal,
    ContainmentService,
    ContainmentStore,
    ContainmentVerificationStatus,
    DeviceEnrollmentClass,
    DeviceTrustPosture,
    GuardianEndpointIsolationPolicy,
    ManagedEndpoint,
    OwnedContainmentFixture,
    ProviderCapabilityState,
    RecoveryEligibility,
    discover_management_providers,
    export_managed_endpoint_schema,
)


def _make_svc(tmp_path: Path) -> ContainmentService:
    return ContainmentService(
        store=ContainmentStore(tmp_path / "containment_test.db"),
        guardian=GuardianEndpointIsolationPolicy(),
    )


def test_provider_discovery_and_schema_export(tmp_path: Path) -> None:
    provs = discover_management_providers()
    assert len(provs) == 5
    assert all(p["host_isolation_enabled"] is False for p in provs)
    states = {p["provider_id"]: p["overall_state"] for p in provs}
    assert states["trinetra_simulation_adapter"] == ProviderCapabilityState.AVAILABLE.value
    assert states["trinetra_owned_fixture_adapter"] == ProviderCapabilityState.LAB_ONLY.value
    assert states["defender_for_endpoint"] == ProviderCapabilityState.LICENSE_REQUIRED.value
    assert states["enterprise_nac_provider"] == ProviderCapabilityState.UNCONFIGURED.value

    schema = export_managed_endpoint_schema(tmp_path / "mep_schema.json")
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"


def test_enrollment_revocation_trust_and_recovery_assessment(tmp_path: Path) -> None:
    svc = _make_svc(tmp_path)
    obs_ep = ManagedEndpoint(display_name="obs", enrollment_class=DeviceEnrollmentClass.OBSERVED_DEVICE)
    with pytest.raises(PermissionError):
        svc.enroll_endpoint(obs_ep, owner_authorized=False)
    with pytest.raises(ValueError):
        svc.enroll_endpoint(obs_ep, owner_authorized=True)

    host_ep = ManagedEndpoint(
        display_name="trinetra-host",
        enrollment_class=DeviceEnrollmentClass.REGISTERED_MANAGED_DEVICE,
        is_trinetra_host=True,
        containment_scope="FIXTURE_PEER_ONLY",
    )
    with pytest.raises(ValueError):
        svc.enroll_endpoint(host_ep, owner_authorized=True)

    lab_ep = ManagedEndpoint(
        managed_endpoint_id="MEP-LAB-1",
        display_name="lab-fixture",
        enrollment_class=DeviceEnrollmentClass.ISOLATED_LAB_DEVICE,
        management_provider="trinetra_owned_fixture_adapter",
        containment_scope="FIXTURE_PEER_ONLY",
    )
    enrolled = svc.enroll_endpoint(lab_ep, owner_authorized=True)
    assert enrolled["owner_authorized"] is True

    t_susp = svc.assess_trust("MEP-LAB-1", ["EV-1"], suspicious_activity=True)
    assert t_susp["posture"] == DeviceTrustPosture.SUSPICIOUS_ACTIVITY.value
    t_conf = svc.assess_trust("MEP-LAB-1", ["EV-2"], provider_confirmed_threat=True)
    assert t_conf["posture"] == DeviceTrustPosture.PROVIDER_CONFIRMED_THREAT.value

    ra_not = svc.assess_recovery("MEP-LAB-1", "CONT-1", verified_findings=["ok"], unresolved_findings=["open-ioc"])
    assert ra_not["eligibility"] == RecoveryEligibility.NOT_READY.value
    ra_ok = svc.assess_recovery("MEP-LAB-1", "CONT-1", verified_findings=["clean"], unresolved_findings=[])
    assert ra_ok["eligibility"] == RecoveryEligibility.READY_FOR_REINTEGRATION_REVIEW.value

    revoked = svc.revoke_endpoint("MEP-LAB-1")
    assert revoked["owner_authorized"] is False
    assert revoked["enrollment_class"] == DeviceEnrollmentClass.UNVERIFIED_DEVICE.value
    assert svc.store.integrity_check() == "ok"


def test_experiments_a_to_f_owned_containment_fixture() -> None:
    fix = OwnedContainmentFixture("LAB-FIX-76")
    try:
        fix.start()
        # Exp A — Normal connectivity
        assert fix.check_peer() == 200
        assert fix.check_management() == 200

        # Exp B & C — Containment restricts peer (403) while management channel stays 200
        res_b = fix.apply_peer_containment()
        assert res_b["scope"] == "ACTUAL_APPLICATION_FIXTURE_CONTAINMENT"
        assert res_b["peer_http_status"] == 403
        assert res_b["management_http_status"] == 200
        assert res_b["verification_status"] == ContainmentVerificationStatus.VERIFIED_CONTAINED.value

        # Exp D — Recovery & authorized reintegration restores peer (200) + management (200)
        res_d = fix.reintegrate_peer()
        assert res_d["reintegrated_verified"] is True
        assert res_d["peer_http_status"] == 200
        assert res_d["management_http_status"] == 200

        # Exp E — Simulated provider failure -> CONTAINMENT_FAILED
        res_e = fix.apply_peer_containment(simulate_provider_fail=True)
        assert res_e["verification_status"] == ContainmentVerificationStatus.CONTAINMENT_FAILED.value

        # Exp F — Unregistered fixture rejected by Guardian
        g = GuardianEndpointIsolationPolicy()
        prop = ContainmentProposal(
            incident_id="INC-F",
            managed_endpoint_id="MEP-UNREGISTERED",
            verified_target_identity="MEP-UNREGISTERED",
            category=ContainmentCategory.APPLICATION_LEVEL_LAB_CONTAINMENT,
            execution_environment="CONTROLLED_APPLICATION_FIXTURE",
            approval_ref="APR-F",
            verification_conditions={"peer_http": 403},
            reintegration_plan={"restore": True},
        )
        assert not g.evaluate(prop, None, expected_plan_hash=prop.plan_hash).allowed
    finally:
        fix.stop()


def test_guardian_endpoint_isolation_policy_25_checks() -> None:
    g = GuardianEndpointIsolationPolicy()
    ep = ManagedEndpoint(
        managed_endpoint_id="MEP-1",
        display_name="lab",
        enrollment_class=DeviceEnrollmentClass.ISOLATED_LAB_DEVICE,
        owner_authorized=True,
        verified_ts=time.time(),
    )

    def _prop(**overrides) -> ContainmentProposal:
        base = dict(
            incident_id="INC-76",
            managed_endpoint_id="MEP-1",
            verified_target_identity="MEP-1",
            category=ContainmentCategory.APPLICATION_LEVEL_LAB_CONTAINMENT,
            containment_scope="FIXTURE_PEER_ONLY",
            execution_environment="CONTROLLED_APPLICATION_FIXTURE",
            approval_ref="APR-76",
            verification_conditions={"peer_http": 403},
            reintegration_plan={"restore": True},
        )
        base.update(overrides)
        return ContainmentProposal(**base)

    ok = _prop(idempotency_key="idem-76-ok")
    d = g.evaluate(ok, ep, expected_plan_hash=ok.plan_hash)
    assert d.allowed is True
    assert len(d.checks) == 25
    # Duplicate idempotency rejected
    assert not g.evaluate(ok, ep, expected_plan_hash=ok.plan_hash).allowed
    # Physical host isolation rejected
    p_host = _prop(execution_environment="PHYSICAL_HOST", idempotency_key="k-host")
    assert not g.evaluate(p_host, ep, expected_plan_hash=p_host.plan_hash).allowed
    # Entire network rejected
    p_all = _prop(containment_scope="ENTIRE_NETWORK", idempotency_key="k-all")
    assert not g.evaluate(p_all, ep, expected_plan_hash=p_all.plan_hash).allowed
    # Missing/expired/revoked approval, tampered hash, management channel lost, OOD/experimental, cmd override
    assert not g.evaluate(_prop(approval_ref=None, idempotency_key="k-noapr"), ep, expected_plan_hash="x").allowed
    p_rev = _prop(idempotency_key="k-rev")
    assert not g.evaluate(p_rev, ep, expected_plan_hash=p_rev.plan_hash, approval_revoked=True).allowed
    p_exp = _prop(expires_at=time.time() - 5, idempotency_key="k-exp")
    assert not g.evaluate(p_exp, ep, expected_plan_hash=p_exp.plan_hash).allowed
    p_tamper = _prop(idempotency_key="k-tamp")
    assert not g.evaluate(p_tamper, ep, expected_plan_hash="BADHASH").allowed
    p_mgmt = _prop(management_connectivity_preserved=False, idempotency_key="k-mgmt")
    assert not g.evaluate(p_mgmt, ep, expected_plan_hash=p_mgmt.plan_hash).allowed
    p_ood = _prop(ood_only=True, idempotency_key="k-ood")
    assert not g.evaluate(p_ood, ep, expected_plan_hash=p_ood.plan_hash).allowed
    p_cmd = _prop(command_override="netsh", idempotency_key="k-cmd")
    assert not g.evaluate(p_cmd, ep, expected_plan_hash=p_cmd.plan_hash).allowed
    g.set_emergency_stop(True)
    p_es = _prop(idempotency_key="k-es")
    assert not g.evaluate(p_es, ep, expected_plan_hash=p_es.plan_hash).allowed


def test_api_routes_auth_and_overview(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TRINETRA_CONTAINMENT_DB_PATH", str(tmp_path / "api_cont.db"))
    import shield_rca.v2.containment.service as svc_mod
    svc_mod._singleton_containment = None

    from api.main import app
    client = TestClient(app)

    ov = client.get("/api/v1/containment/overview")
    assert ov.status_code == 200
    body = ov.json()
    assert body["safe_mode"] is True
    assert body["physical_host_isolation_enabled"] is False
    assert body["real_endpoint_lab_status"] == "REAL_ENDPOINT_ISOLATION_VALIDATION_PENDING"

    for path, payload in (
        ("/api/v1/containment/providers/discover", {}),
        ("/api/v1/containment/endpoints/enroll", {"endpoint": {"display_name": "x"}, "owner_authorized": False}),
        ("/api/v1/containment/endpoints/MEP-NONE/revoke", {}),
        ("/api/v1/containment/trust/assess", {"managed_endpoint_id": "MEP-NONE"}),
        ("/api/v1/containment/recovery/assess", {"managed_endpoint_id": "MEP-NONE", "containment_proposal_id": "C-1"}),
    ):
        resp = client.post(path, json=payload)
        assert resp.status_code == 401, f"Expected 401 for unauthenticated POST {path}, got {resp.status_code}"


def test_all_nine_protected_artifacts_match_approved_manifest() -> None:
    manifest = json.loads((ROOT / "docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json").read_text(encoding="utf-8"))
    entries = manifest["protected_artifacts"]
    assert len(entries) == 9
    for rel, meta in entries.items():
        actual = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        assert actual == meta["sha256"], f"Protected artifact mismatch: {rel}"
