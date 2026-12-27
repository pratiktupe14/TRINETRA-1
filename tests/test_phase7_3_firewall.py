"""TRINETRA v2.0 Phase 7.3 Firewall Management & Network Healing Tests."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from fastapi.testclient import TestClient

from shield_rca.v2.firewall import (
    ConnectionRiskLevel,
    FirewallManagementService,
    FirewallRecommendation,
    FirewallTelemetryStore,
    FirewallVerificationOutcome,
    GuardianFirewallPolicy,
    ManagedRuleState,
    RuleOwnership,
)


def _svc(tmp_path: Path) -> FirewallManagementService:
    s = FirewallManagementService(store=FirewallTelemetryStore(db_path=tmp_path / "fw.db"))
    s.guardian.register_endpoint("EP-LAB-01")
    return s


def _rec(**overrides) -> FirewallRecommendation:
    base = {
        "incident_id": "INC-FW-01",
        "endpoint_id": "EP-LAB-01",
        "evidence_refs": ["EV-101"],
        "target_scope": "198.51.100.10",
        "direction": "OUTBOUND",
        "protocol": "TCP",
        "port_scope": "443",
        "expected_benefit": "Contain simulated C2 beacon",
        "expected_impact": "LOW",
        "evidence_confidence": 0.90,
        "duration_seconds": 300,
        "expires_ts": time.time() + 300,
        "execution_environment": "SIMULATION",
    }
    base.update(overrides)
    return FirewallRecommendation(**base)


def test_discovery_cached_inventory_drift_and_connection_risk(tmp_path):
    svc = _svc(tmp_path)
    caps = svc.discover()
    assert len(caps) == 2
    win = next(c for c in caps if c["provider_id"] == "windows_defender_firewall")
    assert win["read_only"] is True and win["write_enabled"] is False

    # Inject deterministic rule cache to avoid heavy PowerShell in unit test
    svc._cached_rules = [{"rule_id": "R1", "display_name": "Rule 1", "enabled": True, "action": "ALLOW", "direction": "INBOUND", "ownership": "SYSTEM_MANAGED"}]
    svc._cached_rules_ts = time.time()
    b1 = svc.capture_baseline()
    assert b1["drift_events"] == []
    svc._cached_rules[0]["enabled"] = False
    b2 = svc.capture_baseline()
    assert len(b2["drift_events"]) == 1 and b2["drift_events"][0]["change_type"] == "CONFIG_HASH_CHANGED"

    assert svc.assess_connection_risk(remote_ip="198.51.100.5", remote_port=443, has_av_detection=True) == ConnectionRiskLevel.CONFIRMED_PROVIDER_FINDING
    assert svc.assess_connection_risk(remote_ip="", remote_port=0) == ConnectionRiskLevel.INSUFFICIENT_EVIDENCE


def test_guardian_firewall_24_safety_gates():
    g = GuardianFirewallPolicy()
    g.register_endpoint("EP-LAB-01")
    r = _rec()
    kw = dict(rec=r, approval_present=True)
    assert not g.evaluate(**{**kw, "rec": _rec(endpoint_id="UNAUTH"), "idempotency_key": "k1"}).allowed
    assert not g.evaluate(**{**kw, "rec": _rec(execution_environment="PHYSICAL_HOST"), "idempotency_key": "k2"}).allowed
    assert not g.evaluate(**{**kw, "rec": _rec(target_scope="0.0.0.0/0"), "idempotency_key": "k3"}).allowed
    assert not g.evaluate(**{**kw, "rec": _rec(target_scope="*"), "idempotency_key": "k4"}).allowed
    assert not g.evaluate(**{**kw, "rec": _rec(port_scope="3389", direction="INBOUND"), "idempotency_key": "k5"}).allowed
    assert not g.evaluate(**{**kw, "rec": _rec(evidence_refs=[]), "idempotency_key": "k6"}).allowed
    assert not g.evaluate(**{**kw, "rec": _rec(evidence_confidence=0.3), "idempotency_key": "k7"}).allowed
    assert not g.evaluate(**{**kw, "rec": _rec(expires_ts=time.time() - 5), "idempotency_key": "k8"}).allowed
    assert not g.evaluate(**{**kw, "rule_ownership": RuleOwnership.SYSTEM_MANAGED, "idempotency_key": "k9"}).allowed
    assert not g.evaluate(**{**kw, "policy_conflict": True, "idempotency_key": "k10"}).allowed
    assert not g.evaluate(**{**kw, "approval_present": False, "idempotency_key": "k11"}).allowed
    assert not g.evaluate(**{**kw, "approval_expired": True, "idempotency_key": "k12"}).allowed
    assert not g.evaluate(**{**kw, "approval_revoked": True, "idempotency_key": "k13"}).allowed
    assert not g.evaluate(**{**kw, "plan_hash_valid": False, "idempotency_key": "k14"}).allowed
    assert not g.evaluate(**{**kw, "is_experimental_model_only": True, "idempotency_key": "k15"}).allowed
    assert not g.evaluate(**{**kw, "ood_only": True, "idempotency_key": "k16"}).allowed
    assert not g.evaluate(**{**kw, "raw_command": "netsh advfirewall reset", "idempotency_key": "k17"}).allowed
    g.set_emergency_stop(True)
    assert not g.evaluate(**{**kw, "idempotency_key": "k18"}).allowed
    g.set_emergency_stop(False)
    assert g.evaluate(**{**kw, "idempotency_key": "k-ok"}).allowed
    assert not g.evaluate(**{**kw, "idempotency_key": "k-ok"}).allowed


def test_simulated_rule_lifecycle_expiration_rollback_and_restart(tmp_path):
    db_file = tmp_path / "fw_lc.db"
    svc = FirewallManagementService(store=FirewallTelemetryStore(db_path=db_file))
    svc.guardian.register_endpoint("EP-LAB-01")
    ok = svc.simulate_managed_rule(rec=_rec(), idempotency_key="lc-1", approval_ref="APPR-FW-1")
    assert ok["allowed"] is True and ok["managed_rule"]["state"] == ManagedRuleState.VERIFIED.value
    rid = ok["managed_rule"]["managed_rule_id"]

    fail = svc.simulate_managed_rule(rec=_rec(), idempotency_key="lc-2", approval_ref="APPR-FW-2", simulate_connectivity_degraded=True)
    assert fail["managed_rule"]["state"] == ManagedRuleState.ESCALATED.value
    assert fail["verification"]["outcome"] == FirewallVerificationOutcome.CONNECTIVITY_DEGRADED.value

    # Foreign rule rollback rejected
    assert svc.rollback_rule("WINDOWS-SYSTEM-RULE")["ok"] is False
    # Ownership-bound rollback & expiration
    assert svc.expire_rule(rid)["managed_rule"]["state"] == ManagedRuleState.EXPIRED.value
    assert svc.rollback_rule(rid, reason="Test rollback")["rollback"]["status"] == "ROLLED_BACK_SIMULATED"

    # Restart recovery
    svc2 = FirewallManagementService(store=FirewallTelemetryStore(db_path=db_file))
    assert svc2.store.integrity_check() == "ok"
    assert len(svc2.store.list_managed_rules()) == 2


def test_firewall_api_auth_and_protected_hashes(tmp_path, monkeypatch):
    monkeypatch.setenv("TRINETRA_FIREWALL_DB_PATH", str(tmp_path / "api_fw.db"))
    monkeypatch.setenv("TRINETRA_OPERATOR_TOKEN_PATH", str(tmp_path / "op_tok.txt"))
    from api.main import app

    with TestClient(app) as client:
        assert client.get("/api/v1/firewall/overview").status_code == 200
        assert client.get("/api/v1/firewall/profiles").status_code == 200
        assert client.get("/api/v1/firewall/drift").status_code == 200
        assert client.get("/api/v1/firewall/managed-rules").status_code == 200
        assert client.post("/api/v1/firewall/discover").status_code == 401
        assert client.post("/api/v1/firewall/baselines/capture").status_code == 401
        assert client.post("/api/v1/firewall/managed-rules/TRN-FW-1/rollback").status_code == 401

    manifest = json.loads(Path("docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json").read_text(encoding="utf-8"))
    for rel, info in manifest["protected_artifacts"].items():
        assert hashlib.sha256(Path(rel).read_bytes()).hexdigest() == info["sha256"]
