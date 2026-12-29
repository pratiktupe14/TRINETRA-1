"""Comprehensive Phase 9.3.1 hardening & scientific validation tests."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from shield_rca.v3.detection_engineering.alert_manager import create_suppression, matches_suppression, transition_alert
from shield_rca.v3.detection_engineering.correlation import correlate_alerts_by_window, match_offline_indicator
from shield_rca.v3.detection_engineering.event_adapters import (
    load_csv_export,
    load_json_export,
    load_lanl_bounded_sample,
    load_loghub_sample,
    redact_sensitive,
)
from shield_rca.v3.detection_engineering.models import AlertState, EvalStatus
from shield_rca.v3.detection_engineering.service import DetectionEngineeringService
from shield_rca.v3.detection_engineering.sigma_engine import evaluate_sigma_rule_detailed

OP_TOKEN = "trinetra-phase9-3-1-token"
AUTH = {"X-TRINETRA-Token": OP_TOKEN}


def test_strict_boolean_sigma_fixes_false_positive_and_6_states():
    # Rule mirroring Notepad++ updater GUP.exe pattern: selection_img AND NOT filter_legit
    rule_yaml = """title: Suspicious Child Process of Notepad++ Updater - GUP.Exe
id: 99999999-0000-0000-0000-000000000001
level: high
logsource:
  product: windows
  category: process_creation
detection:
  selection:
    ParentImage|endswith: '\\gup.exe'
  filter_legit:
    Image|endswith: '\\notepad++.exe'
  condition: selection and not filter_legit
"""
    # Previously falsely matched unrelated cmd.exe/powershell.exe events!
    r_unrel = evaluate_sigma_rule_detailed(
        rule_yaml,
        {"Image": r"C:\Windows\System32\powershell.exe", "ParentImage": r"C:\Windows\System32\cmd.exe"},
    )
    assert r_unrel["status"] == EvalStatus.NO_MATCH.value
    assert r_unrel["matched"] is False

    # Actual match
    r_hit = evaluate_sigma_rule_detailed(
        rule_yaml,
        {"Image": r"C:\Temp\evil.exe", "ParentImage": r"C:\Program Files\Notepad++\updater\gup.exe"},
    )
    assert r_hit["status"] == EvalStatus.MATCH.value
    assert r_hit["matched"] is True

    # Missing field MUST return INSUFFICIENT_FIELDS, NEVER NO_MATCH
    r_miss = evaluate_sigma_rule_detailed(rule_yaml, {"Image": r"C:\Temp\x.exe"})
    assert r_miss["status"] == EvalStatus.INSUFFICIENT_FIELDS.value
    assert "ParentImage" in r_miss["missing_fields"]

    # Pipe aggregation MUST return UNSUPPORTED
    unsup = """title: Pipe Rule
id: 99999999-0000-0000-0000-000000000002
detection:
  sel:
    Image|endswith: '\\cmd.exe'
  condition: sel | count() > 3
"""
    assert evaluate_sigma_rule_detailed(unsup, {"Image": "cmd.exe"})["status"] == EvalStatus.UNSUPPORTED.value

    # Invalid YAML MUST return ERROR, NEVER NO_MATCH
    assert evaluate_sigma_rule_detailed(":::bad: [yaml", {"Image": "cmd.exe"})["status"] == EvalStatus.ERROR.value


def test_event_adapters_redaction_and_missing_fields():
    assert "[REDACTED]" in redact_sensitive("login password=SuperSecret123 user=a@b.com")
    assert "[EMAIL_REDACTED]" in redact_sensitive("contact admin@example.org")

    j_evs = load_json_export('[{"event_id":"j1","Image":"cmd.exe","CommandLine":"echo secret=xyz","is_malicious":false}]')
    assert len(j_evs) == 1
    assert "[REDACTED]" in j_evs[0].fields["CommandLine"]
    assert j_evs[0].split_bucket == "AUTHORIZED_LABELED_DATASET"

    c_evs = load_csv_export("event_id,product,host,Message\nc1,linux,h1,ok user=foo@bar.com\n")
    assert len(c_evs) == 1
    assert "[EMAIL_REDACTED]" in c_evs[0].fields["Message"]

    ds = Path(r"D:\TRINETRA\dataset")
    if ds.exists():
        win = load_loghub_sample(ds, "loghub_windows", 5)
        assert len(win) == 5
        assert "EventID" in win[0].missing_fields  # Never fabricated
        ssh = load_loghub_sample(ds, "loghub_openssh", 5)
        assert len(ssh) == 5
        lanl_a = load_lanl_bounded_sample(ds, "auth", 5)
        assert len(lanl_a) == 5


def test_indicator_expiry_and_out_of_order_correlation():
    cat = [
        {"indicator_id": "i1", "value": "active.invalid", "type": "domain", "expires_at": "2099-01-01T00:00:00Z"},
        {"indicator_id": "i2", "value": "stale.invalid", "type": "domain", "expires_at": "2020-01-01T00:00:00Z"},
    ]
    assert match_offline_indicator("active.invalid", cat, as_of_iso="2026-12-29T00:00:00Z")["matched"] is True
    exp = match_offline_indicator("stale.invalid", cat, as_of_iso="2026-12-29T00:00:00Z")
    assert exp["matched"] is False
    assert exp["expired_matches_ignored"] == 1

    alerts = [
        {"alert_id": "b", "host": "h1", "first_seen_at": "2026-12-29T10:02:00Z", "attack_techniques": ["T1059"]},
        {"alert_id": "a", "host": "h1", "first_seen_at": "2026-12-29T10:00:00Z", "attack_techniques": ["T1003"]},
        {"alert_id": "c", "host": "h1", "first_seen_at": "2026-12-29T12:00:00Z", "attack_techniques": ["T1490"]},
    ]
    groups = correlate_alerts_by_window(alerts, window_seconds=300)
    assert len(groups) == 2
    assert groups[0]["alert_ids"] == ["a", "b"]
    assert groups[0]["techniques"] == ["T1003", "T1059"]


def test_full_10_state_alert_lifecycle_and_suppression_expiry(tmp_path: Path):
    svc = DetectionEngineeringService(tmp_path, db_path=tmp_path / "det.sqlite", kg_db_path=tmp_path / "kg.sqlite")
    svc.repo.upsert_alert({
        "alert_id": "alt_life", "fingerprint": "fp_life", "run_id": "r1",
        "rule_uid": "u1", "rule_id": "rid1", "rule_title": "Test",
        "source_id": "sigma_hq", "rule_format": "SIGMA_YAML", "severity": "HIGH",
        "confidence": 0.8, "state": AlertState.NEW.value, "host": "h1",
        "scenario_id": "SC1", "event_id": "e1", "is_malicious_ground_truth": False,
        "attack_techniques": ["T1059"], "evidence_json": {},
        "first_seen_at": "2026-12-29T00:00:00Z", "last_seen_at": "2026-12-29T00:00:00Z",
    })
    for nxt in ("TRIAGED", "UNDER_REVIEW", "ACKNOWLEDGED", "CONFIRMED_BY_REVIEW", "RESOLVED", "CLOSED"):
        updated = transition_alert(svc.repo, alert_id="alt_life", target_state=nxt, actor="op", rationale=f"Move to {nxt}")
        assert updated["state"] == nxt
    assert len(updated["transitions"]) == 7

    # Expired suppression must NOT match
    assert matches_suppression([{"rule_id": "rid1", "host_pattern": "*", "active": 1, "expires_at": "2020-01-01T00:00:00Z"}], "rid1", "h1") is None
    sup = create_suppression(svc.repo, rule_id="rid1", host_pattern="h*", reason="Test window", expires_at="2099-01-01T00:00:00Z")
    assert matches_suppression(svc.repo.list_suppressions(active_only=True), "rid1", "h1")["suppression_id"] == sup["suppression_id"]


def test_real_catalog_elastic_quarantine_and_coverage_reconciliation():
    real_db = Path(r"D:\TRINETRA\dataset\12_processed\detection_engineering\trinetra_detection_v3.sqlite")
    if not real_db.exists():
        pytest.skip("Real detection SQLite DB not present.")
    svc = DetectionEngineeringService(Path(r"D:\TRINETRA\dataset"))
    sources = {s["source_id"]: s for s in svc.get_sources()["items"]}
    assert sources["elastic_protection_toml"]["integrity_status"] == "QUARANTINED_UNCONFIRMED_SOURCE"
    assert sources["elastic_protection_toml"]["compiled_count"] == 0
    assert sources["elastic_protection_yara"]["integrity_status"] == "QUARANTINED_UNCONFIRMED_SOURCE"
    assert sources["elastic_protection_yara"]["compiled_count"] == 0
    assert sources["sigma_hq"]["compiled_count"] == 3156

    cov = svc.get_coverage()
    arith = cov["arithmetic_reconciliation"]
    assert arith["sigma_all"] + arith["elastic_all_quarantined"] - arith["overlap"] == arith["raw_union"]
    assert arith["raw_union"] - arith["excluded_non_active_enterprise"] == arith["active_enterprise_matched"]
    assert arith["excluded_non_active_enterprise"] == 8
    assert cov["denominators_8_levels"]["8_operationally_validated_coverage"]["coverage_percent"] == 0.0


def test_new_phase9_3_1_api_endpoints(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", OP_TOKEN)
    monkeypatch.setenv("TRINETRA_DATASET_ROOT", r"D:\TRINETRA\dataset")
    import sys
    cfg = str(Path(__file__).resolve().parents[1] / "configs")
    if cfg not in sys.path:
        sys.path.insert(0, cfg)
    from api.v3_detection_routes import v3_detection_router
    app = FastAPI()
    app.include_router(v3_detection_router)
    client = TestClient(app)
    assert client.get("/api/v3/detection/event-adapters").status_code == 200
    assert client.get("/api/v3/detection/correlation/groups").status_code == 200
    # Sensitive event sample read enforces HTTP 401
    assert client.get("/api/v3/detection/events/sample?source=loghub_openssh").status_code == 401
    r_ok = client.get("/api/v3/detection/events/sample?source=loghub_openssh&max_lines=5", headers=AUTH)
    assert r_ok.status_code == 200
    assert r_ok.json()["count"] == 5
