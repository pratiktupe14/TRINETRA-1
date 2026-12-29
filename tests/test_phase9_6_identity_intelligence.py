"""Focused tests for TRINETRA v3.0 Phase 9.6 Identity & Authentication Intelligence."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.identity_intelligence.analytics_governance import (
    build_account_health_and_reviews,
    build_auth_windows_and_sessions,
    build_identity_inventory,
    evaluate_ueba_baselines,
    parse_directory_export_safe,
)
from shield_rca.v3.identity_intelligence.authentication_events import (
    generate_synthetic_identity_fixture,
    parse_loghub_linux,
    parse_loghub_openssh,
)
from shield_rca.v3.identity_intelligence.authorization import check_id_authorized
from shield_rca.v3.identity_intelligence.bridges_graph import (
    build_cyberheal_identity_advisories,
    build_identity_detection_compatibility,
    build_identity_graph,
    build_identity_twin_state,
)
from shield_rca.v3.identity_intelligence.privacy import (
    is_credential_field_name,
    pseudonymize_identity,
    redact_identity_text,
)
from shield_rca.v3.identity_intelligence.service import IdentityIntelligenceV3Service
from shield_rca.v3.identity_intelligence.source_registry import audit_identity_sources


def test_identity_privacy_namespace_and_secret_redaction():
    assert pseudonymize_identity("alice", namespace="lanl_unified") != pseudonymize_identity("alice", namespace="loghub_openssh")
    assert "alice" not in pseudonymize_identity("alice", namespace="lanl_unified")
    assert "supersecret" not in redact_identity_text("mfa_code=supersecret password=pw123")
    assert is_credential_field_name("ntlm_hash") is True
    assert is_credential_field_name("department") is False


def test_ad_export_adapter_strips_credentials():
    raw = "samAccountName,department,password_hash,session_cookie,mfa_enrolled\njdoe,SOC,aad3b435,abc,true\n"
    res = parse_directory_export_safe(raw, fmt="csv")
    assert res["capability_state"] == "EXPORT_ONLY"
    assert res["live_domain_connected"] is False
    assert "password_hash" in res["credential_columns_stripped"]
    assert "session_cookie" in res["credential_columns_stripped"]
    assert "jdoe" not in str(res["records"])


def test_auth_default_disabled_and_ttl_expiry(tmp_path: Path):
    svc = IdentityIntelligenceV3Service(dataset_root=None, db_path=tmp_path / "id.sqlite")
    denied = svc.run_authorized_replay(source_id="synthetic_fixture", operator="op")
    assert denied["status"] == "DENIED" and denied["reason"] == "COLLECTION_DISABLED"

    auth = svc.create_auth(operator="op", approved_source="synthetic_fixture", scope="t", categories=["dataset_replay"], purpose="test", expires_in_hours=1)
    aid = auth["authorization_id"]
    svc.transition_auth(aid, "ACTIVE", "op", "enable")
    ok, rsn, _ = check_id_authorized(svc.repo, approved_source="synthetic_fixture", category="dataset_replay")
    assert ok is True and rsn == "AUTHORIZED"

    ok_e, rsn_e, _ = check_id_authorized(svc.repo, approved_source="synthetic_fixture", category="dataset_replay", now_dt=datetime.now(timezone.utc) + timedelta(hours=2))
    assert ok_e is False and rsn_e == "AUTHORIZATION_EXPIRED"


def test_synthetic_health_sod_mfa_twin_and_cyberheal_isolation():
    fix = generate_synthetic_identity_fixture()
    h, rv, rk = build_account_health_and_reviews(fix["items"])
    assert len(h) == 4 and len(rv) == 4 and len(rk) == 4
    assert all(r["account_mutation_authorized"] == 0 for r in rk)
    advs = build_cyberheal_identity_advisories(rv, rk)
    assert all(a["guardian_required"] and not a["account_mutation_enabled"] and not a["host_execution_enabled"] for a in advs)

    t1 = build_identity_twin_state(source_namespace="s", identities_count=4, events_count=10, health_count=4, risk_count=4)
    t2 = build_identity_twin_state(source_namespace="s", identities_count=4, events_count=10, health_count=4, risk_count=4)
    assert t1.snapshot_id != t2.snapshot_id
    assert t1.legacy_network_models_altered is False


def test_windows_cbs_honesty_and_detection_compat():
    ds = Path(r"D:\TRINETRA\dataset")
    sources = {s["source_id"]: s for s in audit_identity_sources(ds if ds.exists() else None)}
    assert "windows_security_auth_events" in sources["loghub_windows"]["unsupported_purposes"]
    compat = build_identity_detection_compatibility()
    assert any(c["outcome"] == "INSUFFICIENT_FIELDS" and c["source"] == "loghub_windows" for c in compat)
    assert any(c["outcome"] == "UNSUPPORTED" and "elastic" in c["source"] for c in compat)


def test_identity_api_auth_and_sensitive_read_protection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    token = "test-idi-token-96"
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", token)
    monkeypatch.setenv("TRINETRA_IDENTITY_V3_DB_PATH", str(tmp_path / "api_id.sqlite"))

    from api.main import app

    client = TestClient(app)
    assert client.get("/api/v3/identity-intelligence/overview").status_code == 200
    assert client.get("/api/v3/identity-intelligence/auth-events").status_code == 401
    assert client.post("/api/v3/identity-intelligence/sources/refresh").status_code == 401
    assert client.post("/api/v3/identity-intelligence/viewer/export", json={"dataset": "identities", "fmt": "csv"}).status_code == 401

    headers = {"X-TRINETRA-Token": token}
    r_auth = client.post(
        "/api/v3/identity-intelligence/authorizations",
        headers=headers,
        json={"approved_source": "synthetic_fixture", "scope": "api_t", "categories": ["dataset_replay"], "purpose": "api test", "expires_in_hours": 1},
    )
    assert r_auth.status_code == 200
    assert r_auth.json()["operator"] == "authenticated_local_operator"
    assert client.get("/api/v3/identity-intelligence/auth-events", headers=headers).status_code == 200
