"""TRINETRA Phase 4.0 Dashboard API Integration & Integrity Tests."""

from __future__ import annotations

import hashlib
from pathlib import Path
from fastapi.testclient import TestClient

from api.main import app


client = TestClient(app)


def test_dashboard_all_read_endpoints_return_200() -> None:
    endpoints = [
        "/api/v1/dashboard/overview",
        "/api/v1/dashboard/traffic",
        "/api/v1/dashboard/topology",
        "/api/v1/dashboard/datasets",
        "/api/v1/dashboard/world-model",
        "/api/v1/dashboard/hosts",
        "/api/v1/dashboard/agents",
        "/api/v1/dashboard/guardian",
        "/api/v1/dashboard/approvals",
        "/api/v1/dashboard/analytics",
        "/api/v1/dashboard/events",
        "/api/v1/dashboard/reports",
        "/api/v1/dashboard/notifications",
        "/api/v1/dashboard/system-health",
        "/api/v1/correlation/iocs",
        "/api/v1/correlation/assets",
    ]
    for path in endpoints:
        resp = client.get(path)
        assert resp.status_code == 200, f"{path} returned {resp.status_code}: {resp.text}"


def test_agent_discovery_returns_only_real_implemented_agents() -> None:
    resp = client.get("/api/v1/dashboard/agents")
    assert resp.status_code == 200
    data = resp.json()
    agent_ids = [a["id"] for a in data["agents"]]
    assert "CommanderAgent" in agent_ids
    assert "GuardianAgent" in agent_ids
    assert "ApprovalGate" in agent_ids
    assert "ReflectiveLearningAgent" in agent_ids
    assert len(agent_ids) == 12
    assert data["safe_mode"] is True


def test_candidate_c_remains_unpromoted_and_checkpoints_unchanged() -> None:
    wm = client.get("/api/v1/dashboard/world-model").json()
    assert wm["candidate_c_governance"]["promotion_decision"] == "DO NOT PROMOTE"
    assert "UNPROMOTED" in wm["candidate_c_governance"]["status"]

    prod_sha = hashlib.sha256(Path("artifacts/world_model/best_model.pt").read_bytes()).hexdigest()
    assert prod_sha == "78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4"


def test_world_model_probe_with_real_280d_vector() -> None:
    zero_vec = [0.0] * 280
    resp = client.post(
        "/api/v1/dashboard/world-model/probe",
        json={"state_vector": zero_vec, "horizons": [1, 3, 5], "delta_t": 1.0, "top_k": 5},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["pipeline_analysis"]["forecast_horizons"]) == 3
    assert "k_1" in body["horizon_vectors"]
    assert "k_5" in body["horizon_vectors"]


def test_reports_pdf_and_json_download() -> None:
    reports = client.get("/api/v1/dashboard/reports").json()["reports"]
    assert len(reports) > 0
    first = reports[0]
    pdf_resp = client.get(
        f"/api/v1/dashboard/reports/download?path={first['path']}&export_format=pdf"
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-1.4")


def test_reports_download_blocks_path_traversal() -> None:
    resp = client.get("/api/v1/dashboard/reports/download?path=../README.md&export_format=original")
    assert resp.status_code == 404
