"""Comprehensive isolated tests for TRINETRA v3.0 Phase 9.3 Detection Engineering."""

from __future__ import annotations

import hashlib
import os
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from shield_rca.v3.detection_engineering.alert_manager import create_suppression, transition_alert
from shield_rca.v3.detection_engineering.models import AlertState
from shield_rca.v3.detection_engineering.replay_engine import run_offline_replay
from shield_rca.v3.detection_engineering.service import DetectionEngineeringService
from shield_rca.v3.detection_engineering.sigma_engine import evaluate_sigma_rule_on_event, validate_sigma_yaml
from shield_rca.v3.detection_engineering.yara_engine import run_synthetic_yara_scan, validate_yara_text

OP_TOKEN = "trinetra-phase9-3-test-token"
AUTH_HEADERS = {"X-TRINETRA-Token": OP_TOKEN}


def _make_isolated_service(tmp_path: Path) -> DetectionEngineeringService:
    ds_root = tmp_path / "ds"
    sigma_dir = ds_root / "07_detection_rules" / "sigma" / "sigma-master" / "sigma-master" / "rules" / "windows"
    sigma_dir.mkdir(parents=True)
    (sigma_dir / "ps_encoded.yml").write_text(
        """title: Suspicious Encoded PowerShell Test
id: 11111111-1111-1111-1111-111111111111
status: test
level: high
tags:
  - attack.execution
  - attack.t1059.001
logsource:
  product: windows
  category: process_creation
detection:
  selection:
    CommandLine|contains: '-EncodedCommand'
  condition: selection
""",
        encoding="utf-8",
    )
    (sigma_dir / "vssadmin_shadow.yml").write_text(
        """title: VSSAdmin Delete Shadows Test
id: 22222222-2222-2222-2222-222222222222
status: stable
level: critical
tags:
  - attack.impact
  - attack.t1490
logsource:
  product: windows
  category: process_creation
detection:
  selection:
    CommandLine|contains|all:
      - 'vssadmin'
      - 'delete shadows'
  condition: selection
""",
        encoding="utf-8",
    )
    db_path = tmp_path / "det_v3.sqlite"
    kg_path = tmp_path / "kg_v3.sqlite"
    con = sqlite3.connect(str(kg_path))
    try:
        con.executescript(
            """
            CREATE TABLE kg_snapshots (snapshot_id TEXT PRIMARY KEY, status TEXT, created_at TEXT);
            CREATE TABLE kg_entities (snapshot_id TEXT, entity_id TEXT, source_id TEXT, display_name TEXT, entity_type TEXT, domain TEXT, validity_state TEXT);
            CREATE TABLE kg_relationships (snapshot_id TEXT, source_entity_id TEXT, target_entity_id TEXT, relationship_type TEXT);
            INSERT INTO kg_snapshots VALUES ('kgs_test', 'ACTIVE', '2026-12-29T00:00:00Z');
            INSERT INTO kg_entities VALUES ('kgs_test', 'e1', 'T1059.001', 'PowerShell', 'ATTACK_SUBTECHNIQUE', 'ENTERPRISE', 'ACTIVE');
            INSERT INTO kg_entities VALUES ('kgs_test', 'e2', 'T1490', 'Inhibit System Recovery', 'ATTACK_TECHNIQUE', 'ENTERPRISE', 'ACTIVE');
            INSERT INTO kg_entities VALUES ('kgs_test', 'e3', 'T1001', 'Data Obfuscation', 'ATTACK_TECHNIQUE', 'ENTERPRISE', 'ACTIVE');
            """
        )
        con.commit()
    finally:
        con.close()
    return DetectionEngineeringService(ds_root, db_path=db_path, kg_db_path=kg_path)


def test_sigma_pysigma_and_yara_validation():
    good_sigma = """title: Good Rule
id: 33333333-3333-3333-3333-333333333333
level: medium
logsource:
  product: windows
  category: process_creation
detection:
  selection:
    Image|endswith: '\\cmd.exe'
  condition: selection
"""
    res = validate_sigma_yaml(good_sigma)
    assert res["valid"] is True
    assert "pySigma" in res["engine"]
    assert evaluate_sigma_rule_on_event(good_sigma, {"Image": r"C:\Windows\System32\cmd.exe"}) is True
    assert evaluate_sigma_rule_on_event(good_sigma, {"Image": r"C:\Windows\System32\notepad.exe"}) is False

    bad_yara = validate_yara_text("rule broken { condition: }")
    assert bad_yara["valid"] is False
    yres = run_synthetic_yara_scan()
    assert yres["rules_compiled"] == 3
    assert yres["fixtures_scanned"] == 5
    assert yres["fixture_hits"] == 3
    assert yres["accuracy"] == 1.0


def test_catalog_replay_dedup_alerts_coverage_and_bridge(tmp_path: Path):
    svc = _make_isolated_service(tmp_path)
    build = svc.rebuild_catalog(max_sigma_ast=50, max_yara_compile=10)
    assert build["rules_indexed"] == 2
    assert build["attack_links_indexed"] == 2

    # Pass 1 creates alerts
    r1 = run_offline_replay(svc.repo, max_sigma_rules=50, include_duplicate_pass=False)
    assert r1["true_positives"] == 2
    assert r1["false_positives"] == 0
    assert r1["alerts_created"] == 2

    # Pass 2 deduplicates identically
    r2 = run_offline_replay(svc.repo, max_sigma_rules=50, include_duplicate_pass=True)
    assert r2["alerts_created"] == 0
    assert r2["alerts_deduplicated"] >= 2

    # Alert lifecycle & transition audit
    alerts = svc.list_alerts()["items"]
    aid = alerts[0]["alert_id"]
    moved = transition_alert(svc.repo, alert_id=aid, target_state=AlertState.TRIAGED.value, actor="analyst", rationale="Confirmed synthetic lab match")
    assert moved["state"] == "TRIAGED"
    assert len(moved["transitions"]) == 2
    with pytest.raises(ValueError):
        transition_alert(svc.repo, alert_id=aid, target_state=AlertState.RESOLVED.value, actor="analyst", rationale="")

    # Coverage vs mocked KG snapshot
    cov = svc.get_coverage()
    assert cov["kg_active_enterprise_techniques"] == 3
    assert cov["techniques_matched_in_kg"] == 2
    assert cov["gaps_total"] == 1
    assert cov["top_gaps"][0]["technique_id"] == "T1001"

    # Suppression rule
    sup = create_suppression(svc.repo, rule_id="11111111-1111-1111-1111-111111111111", host_pattern="win-lab-*", reason="Lab suppression test")
    assert sup["active"] == 1
    assert svc.deactivate_suppression(sup["suppression_id"]) is True

    # Guardian-isolated CyberHeal advisory bridge packet
    pkt = svc.build_cyberheal_packet(aid, "ThreatIntelAgent")
    assert pkt["guardian_required"] is True
    assert pkt["remediation_authorized"] is False
    assert pkt["host_execution_enabled"] is False
    assert pkt["kill_process_suppressed"] is True
    assert pkt["safe_mode"] is True


def test_detection_api_auth_and_isolation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    svc = _make_isolated_service(tmp_path)
    svc.rebuild_catalog(max_sigma_ast=50, max_yara_compile=10)
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", OP_TOKEN)
    monkeypatch.setenv("TRINETRA_DATASET_ROOT", str(svc.dataset_root))
    monkeypatch.setenv("TRINETRA_DETECTION_DB_PATH", str(svc.db_path))
    monkeypatch.setenv("TRINETRA_KG_DB_PATH", str(svc.kg_db_path))

    import sys
    cfg_dir = str(Path(__file__).resolve().parents[1] / "configs")
    if cfg_dir not in sys.path:
        sys.path.insert(0, cfg_dir)
    from fastapi import FastAPI
    from api.v3_detection_routes import v3_detection_router

    app = FastAPI()
    app.include_router(v3_detection_router)
    client = TestClient(app)

    # Read-only endpoints succeed
    ov = client.get("/api/v3/detection/overview")
    assert ov.status_code == 200
    assert ov.json()["rules"]["total_rules"] == 2
    assert ov.json()["safe_mode"] is True
    assert client.get("/api/v3/detection/rules").status_code == 200
    assert client.get("/api/v3/detection/coverage").status_code == 200

    # Mutations strictly reject unauthenticated callers (HTTP 401)
    assert client.post("/api/v3/detection/replay/run", json={}).status_code == 401
    assert client.post("/api/v3/detection/yara/fixture-test").status_code == 401
    assert client.post("/api/v3/detection/suppressions", json={"rule_id": "x", "reason": "test"}).status_code == 401

    # Authenticated mutation succeeds
    rep = client.post("/api/v3/detection/replay/run", json={"max_sigma_rules": 50}, headers=AUTH_HEADERS)
    assert rep.status_code == 200
    assert rep.json()["true_positives"] == 2


def test_real_dataset_sqlite_catalog_present():
    real_db = Path(r"D:\TRINETRA\dataset\12_processed\detection_engineering\trinetra_detection_v3.sqlite")
    if not real_db.exists():
        pytest.skip("Real detection SQLite catalog not materialized on this host.")
    svc = DetectionEngineeringService(Path(r"D:\TRINETRA\dataset"))
    ov = svc.get_overview()
    assert ov["rules"]["total_rules"] >= 6000
    assert ov["rules"]["kill_process_actions_suppressed"] == 1984
    assert ov["sources_count"] == 4
    assert ov["coverage_summary"]["techniques_matched_in_kg"] >= 400
    assert ov["safe_mode"] is True
