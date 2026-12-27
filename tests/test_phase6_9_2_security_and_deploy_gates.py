"""TRINETRA Phase 6.9.2 Mandatory Security & Local Deployment Acceptance Gate Tests."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def sec_client(tmp_path, monkeypatch):
    monkeypatch.setenv("TRINETRA_DB_PATH", str(tmp_path / "cyberheal.db"))
    monkeypatch.setenv("TRINETRA_INCIDENT_STORE_JSON", str(tmp_path / "store.json"))
    monkeypatch.setenv("TRINETRA_RLM_PATH", str(tmp_path / "rlm.jsonl"))
    monkeypatch.setenv("TRINETRA_EXPERIENCE_STORE_PATH", str(tmp_path / "exp.json"))
    monkeypatch.setenv("TRINETRA_RECOMMENDATION_REGISTRY_PATH", str(tmp_path / "rec.json"))
    monkeypatch.setenv("TRINETRA_SHADOW_DB_PATH", str(tmp_path / "shadow.db"))
    monkeypatch.setenv("TRINETRA_OPERATOR_TOKEN_PATH", str(tmp_path / "op_token.txt"))
    monkeypatch.setenv("SAFE_MODE", "true")
    monkeypatch.setenv("CYBERHEAL_SAFE_MODE", "true")
    from api.main import app
    with TestClient(app) as client:
        yield client, tmp_path


def test_gate_report_download_blocks_secrets_tokens_and_dbs(sec_client):
    client, tmp_path = sec_client
    # Must deny runtime_logs/.trinetra_operator_token, SQLite DBs, .pt checkpoints, and parent traversal
    blocked_paths = [
        "artifacts/runtime_logs/.trinetra_operator_token",
        "artifacts/incidents/cyberheal.db",
        "artifacts/world_model/best_model.pt",
        "../../etc/passwd",
        ".env",
    ]
    for p in blocked_paths:
        resp = client.get("/api/v1/dashboard/reports/download", params={"path": p, "export_format": "original"})
        assert resp.status_code in (400, 403, 404), f"Sensitive path {p} was not blocked: {resp.status_code}"

    # Verify legitimate JSON artifact report inside artifacts/ succeeds cleanly with sanitized Content-Disposition
    reg_file = Path("artifacts/world_model/model_manifest.json")
    if reg_file.is_file():
        ok = client.get(
            "/api/v1/dashboard/reports/download",
            params={"path": "artifacts/world_model/model_manifest.json", "export_format": "original"},
        )
        assert ok.status_code == 200
        assert "attachment;" in ok.headers.get("content-disposition", "")


def test_gate_zero_secrets_or_operator_tokens_leaked_in_bundle_or_health(sec_client):
    client, _ = sec_client
    from api.security import get_or_create_local_operator_token

    tok = get_or_create_local_operator_token()
    assert len(tok) >= 24

    for ep in ("/health", "/api/v1/health", "/api/v1/dashboard/system-health", "/api/v1/audit/verify"):
        r = client.get(ep)
        assert r.status_code == 200
        body_txt = r.text
        assert tok not in body_txt, f"Operator token leaked in {ep} response"
        assert body_txt.count("SUPABASE_SERVICE_KEY") == 0

    dist_dir = Path("dist")
    if dist_dir.is_dir():
        for js_file in dist_dir.rglob("*.js"):
            content = js_file.read_text(encoding="utf-8", errors="ignore")
            assert tok not in content, f"Operator token found in built frontend asset {js_file}"


def test_gate_live_role_rbac_and_sensitive_auth_boundaries(sec_client):
    client, _ = sec_client
    from api.security import get_or_create_local_operator_token

    tok = get_or_create_local_operator_token()
    # Viewer / analyst role blocked on live capture authorization
    r_rbac = client.post(
        "/api/v1/monitor/live/authorize",
        headers={"X-TRINETRA-Token": tok, "X-TRINETRA-Role": "analyst"},
        json={
            "interface": "Wi-Fi",
            "owner_confirmed": True,
            "passive_only_confirmed": True,
            "metadata_only_confirmed": True,
        },
    )
    assert r_rbac.status_code == 403

    # Unauthenticated PCAP / NetFlow outside roots rejected
    r_nf = client.post("/api/v1/netflow/analyze", json={"source_path": "C:\\Windows\\System32\\drivers\\etc\\hosts"})
    assert r_nf.status_code in (401, 403, 422)


def test_gate_windows_launcher_checkonly_passes():
    res = subprocess.run(
        ["cmd", "/c", "START_TRINETRA.bat", "-CheckOnly"],
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )
    assert res.returncode == 0, f"START_TRINETRA.bat -CheckOnly failed:\n{res.stdout}\n{res.stderr}"
    assert "[CHECK_ONLY]" in res.stdout
    assert "SAFE_MODE=True" in res.stdout or "chain_valid=True" in res.stdout
