"""Focused tests for TRINETRA v3.0 Phase 9.5 Network Intelligence & Phase 9.4 reconciliations."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.endpoint_intelligence.collectors_adapter import discover_capabilities, read_windows_events_safe
from shield_rca.v3.endpoint_intelligence.service import EndpointIntelligenceV3Service
from shield_rca.v3.network_intelligence.authorization import check_source_authorized
from shield_rca.v3.network_intelligence.flow_engine import (
    build_devices_and_topology,
    build_multi_window_aggregates,
    generate_benign_fixture_flows,
)
from shield_rca.v3.network_intelligence.health_baselines import (
    assess_network_risk,
    compute_causal_baseline,
    detect_causal_anomalies,
    evaluate_network_health,
)
from shield_rca.v3.network_intelligence.privacy import (
    neutralize_spreadsheet_formula,
    pseudonymize,
    redact_str,
    safe_html,
    validate_safe_export_path,
)
from shield_rca.v3.network_intelligence.service import NetworkIntelligenceV3Service
from shield_rca.v3.network_intelligence.source_registry import audit_network_sources
from shield_rca.v3.network_intelligence.universal_viewer import export_rows, read_back_for_fidelity


def test_phase9_4_windows_event_log_dependency_missing_separation():
    caps = discover_capabilities()
    we = caps["collectors"]["windows_events"]
    assert we["status"] in {"AVAILABLE", "DEPENDENCY_MISSING", "UNSUPPORTED_PLATFORM"}
    ev = read_windows_events_safe("Application")
    assert ev["status"] in {"AVAILABLE", "DEPENDENCY_MISSING", "UNSUPPORTED_PLATFORM"}


def test_phase9_4_per_collector_timings_recorded(tmp_path: Path):
    svc = EndpointIntelligenceV3Service(dataset_root=None, db_path=tmp_path / "epi.sqlite")
    auth = svc.create_auth(
        operator="authenticated_local_operator",
        allowed_collectors=["resource_monitor"],
        purpose="timing verification",
    )
    svc.transition_auth(auth["authorization_id"], "PENDING", "authenticated_local_operator", "ok")
    svc.transition_auth(auth["authorization_id"], "APPROVED", "authenticated_local_operator", "ok")
    svc.transition_auth(auth["authorization_id"], "ACTIVE", "authenticated_local_operator", "ok")
    snap = svc.collect_authorized_snapshot(operator="authenticated_local_operator", collectors=["resource_monitor"])
    assert "collector_timings_ms" in snap
    assert "resource_monitor" in snap["collector_timings_ms"]
    assert snap["collector_timings_ms"]["resource_monitor"] >= 0.0


def test_network_auth_default_disabled_and_expiry(tmp_path: Path):
    svc = NetworkIntelligenceV3Service(dataset_root=None, db_path=tmp_path / "net.sqlite")
    denied = svc.run_authorized_replay(source_id="benign_fixture", operator="op")
    assert denied["status"] == "DENIED"
    assert denied["reason"] == "COLLECTION_DISABLED"

    auth = svc.create_auth(
        operator="op",
        mode="CONTROLLED_FIXTURE",
        approved_source="benign_fixture",
        scope="unit_test",
        metadata_categories=["dataset_replay"],
        purpose="test",
        expires_in_hours=1,
    )
    aid = auth["authorization_id"]
    svc.transition_auth(aid, "ACTIVE", "op", "enable")
    ok, reason, _ = check_source_authorized(svc.repo, approved_source="benign_fixture", category="dataset_replay")
    assert ok is True and reason == "AUTHORIZED"

    ok_exp, reason_exp, _ = check_source_authorized(
        svc.repo,
        approved_source="benign_fixture",
        category="dataset_replay",
        now_dt=datetime.now(timezone.utc) + timedelta(hours=2),
    )
    assert ok_exp is False and reason_exp == "AUTHORIZATION_EXPIRED"


def test_privacy_formula_xss_and_path_guards(tmp_path: Path):
    assert pseudonymize("10.0.0.1", "ip") == pseudonymize("10.0.0.1", "ip")
    assert "10.0.0.1" not in pseudonymize("10.0.0.1", "ip")
    assert neutralize_spreadsheet_formula("=CMD|' /C calc'!A0").startswith("'")
    assert neutralize_spreadsheet_formula("@SUM(A1:A2)").startswith("'")
    assert "secret123" not in redact_str("password=secret123")
    assert "user@example.com" not in redact_str("contact user@example.com")
    assert "&lt;script&gt;" in safe_html("<script>x</script>")
    ok_bad, _ = validate_safe_export_path(tmp_path / "cyberheal.db", [tmp_path])
    assert ok_bad is False
    ok_env, _ = validate_safe_export_path(tmp_path / ".env", [tmp_path])
    assert ok_env is False


def test_flow_windows_devices_topology_and_causal_baselines():
    flows = generate_benign_fixture_flows(30)
    windows = build_multi_window_aggregates(flows, source_id="benign_fixture")
    assert {w["window_seconds"] for w in windows} == {10, 60, 300, 900, 3600}
    devs, edges = build_devices_and_topology(flows, source_id="benign_fixture")
    assert len(devs) > 0 and len(edges) > 0

    health = evaluate_network_health(windows, source_id="benign_fixture")
    assert health[0]["metrics"]["attack_inferred_from_health"] is False

    bl = compute_causal_baseline("flow_count", "benign_fixture", [1, 2, 3], warmup_min=5)
    assert bl["status"] == "WARMING_UP" and bl["median_val"] is None

    spike_windows = [{"window_id": f"w{i}", "flow_count": 10 if i < 6 else 100, "window_start_ts": i * 300} for i in range(8)]
    _, anoms = detect_causal_anomalies(spike_windows, scope_id="s", warmup_min=5, z_threshold=3.5)
    assert len(anoms) >= 1
    assert anoms[0]["status"] == "STATISTICAL_DEVIATION_NOT_CONFIRMED_ATTACK"
    assert len(anoms[0]["benign_alternatives"]) >= 2

    risk = assess_network_risk(asset_id="s", anomaly_count=len(anoms), has_ground_truth=False, health_state="HEALTHY_OBSERVED", correlated_endpoint=False)
    assert risk["remediation_authorized"] is False


def test_honest_source_registry_and_legacy_model_isolation(tmp_path: Path):
    svc = NetworkIntelligenceV3Service(dataset_root=None, db_path=tmp_path / "iso.sqlite")
    wm = svc.get_world_model_compat()
    assert wm["compatibility_status"] == "INCOMPATIBLE_FEATURE_SPACE"
    assert wm["legacy_280d_altered"] is False
    assert wm["training_performed"] is False
    adv = svc.get_cyberheal_advisories()
    assert adv[0]["guardian_required"] is True
    assert adv[0]["remediation_authorized"] is False
    assert adv[0]["host_execution_enabled"] is False
    missing_sources = audit_network_sources(None)
    assert all(s["classification"] == "MISSING" for s in missing_sources)


def test_universal_viewer_round_trip_and_pdf_missing(tmp_path: Path):
    rows = [
        {"id": "r1", "label": "=1+1", "score": 9.5},
        {"id": "r2", "label": "normal", "score": 2.0},
    ]
    for fmt in ("csv", "tsv", "json", "jsonl", "parquet", "xlsx", "html", "txt"):
        op = tmp_path / f"rt.{fmt}"
        res = export_rows(rows, fmt=fmt, out_path=op, allowed_roots=[tmp_path])
        assert res["status"] == "OK"
        assert res["row_count"] == 2
        if fmt in ("csv", "tsv", "json", "jsonl", "parquet", "xlsx"):
            rb = read_back_for_fidelity(op, fmt)
            assert len(rb) == 2
    pdf = export_rows(rows, fmt="pdf", out_path=tmp_path / "rt.pdf", allowed_roots=[tmp_path])
    assert pdf["status"] == "OK" and pdf["signature_ok"] is True


def test_network_api_auth_enforcement_and_trusted_operator(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    token = "test-neti-local-token-xyz"
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", token)
    monkeypatch.setenv("TRINETRA_NETWORK_V3_DB_PATH", str(tmp_path / "api_net.sqlite"))
    monkeypatch.setenv("TRINETRA_ENDPOINT_V3_DB_PATH", str(tmp_path / "api_epi.sqlite"))

    from api.main import app

    client = TestClient(app)
    assert client.get("/api/v3/network-intelligence/overview").status_code == 200
    assert client.post("/api/v3/network-intelligence/sources/refresh").status_code == 401
    assert client.post("/api/v3/network-intelligence/replay", json={"source_id": "benign_fixture"}).status_code == 401

    headers = {"X-TRINETRA-Token": token}
    r_create = client.post(
        "/api/v3/network-intelligence/authorizations",
        headers=headers,
        json={
            "mode": "CONTROLLED_FIXTURE",
            "approved_source": "benign_fixture",
            "scope": "api_test",
            "metadata_categories": ["dataset_replay"],
            "purpose": "API auth test",
            "expires_in_hours": 1,
        },
    )
    assert r_create.status_code == 200
    assert r_create.json()["operator"] == "authenticated_local_operator"

    # Phase 9.4 reconciliation: forged operator name in request body must be ignored!
    r_epi = client.post(
        "/api/v3/endpoint-intelligence/authorizations",
        headers=headers,
        json={
            "allowed_collectors": ["resource_monitor"],
            "purpose": "reconcile spoof test",
            "operator": "spoofed_admin",
        },
    )
    assert r_epi.status_code == 200
    assert r_epi.json()["operator"] == "authenticated_local_operator"
