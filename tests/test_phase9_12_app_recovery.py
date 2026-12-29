"""Focused unit, real fixture, config security, circuit-breaker, snapshot, DB & API tests for Phase 9.12."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shield_rca.v3.application_recovery.config_and_deps import analyze_dependency_graph, restore_config_atomic, validate_config_text
from shield_rca.v3.application_recovery.contracts import build_application_registry, probe_runtime_compatibility
from shield_rca.v3.application_recovery.experiments_ar01_ar40 import evaluate_predictive_maintenance_baseline
from shield_rca.v3.application_recovery.fixture_executors import (
    CircuitBreaker,
    SnapshotManager,
    run_fastapi_loopback_fixture,
    run_python_fixture_test,
    run_react_build_copy_fixture,
    run_sqlite_recovery_fixture,
)
from shield_rca.v3.application_recovery.storage_and_service import ApplicationRecoveryRepository


def test_config_parsers_xxe_guard_secret_redaction_and_atomic_restore(tmp_path: Path):
    assert validate_config_text("json", '{"ok": true}')["valid"] is True
    assert validate_config_text("yaml", "a: [unclosed")["valid"] is False
    assert validate_config_text("toml", "a = ")["valid"] is False
    assert validate_config_text("ini", "[broken")["valid"] is False
    assert validate_config_text("xml", "<!DOCTYPE foo><a/>")["error"] == "XXE_DOCTYPE_REJECTED"
    env_res = validate_config_text("env", "APP=demo\nDB_PASSWORD=topsecret")
    assert env_res["valid"] is True and env_res["redacted"]["DB_PASSWORD"] == "[REDACTED]"

    # Preserves unrelated keys on atomic restore!
    target = tmp_path / "cfg.json"
    target.write_text('{"mode": "broken", "keep_me": 42}', encoding="utf-8")
    restore_config_atomic(target, b'{"mode": "healthy"}', preserve_extra_keys=True)
    loaded = json.loads(target.read_text(encoding="utf-8"))
    assert loaded["mode"] == "healthy" and loaded["keep_me"] == 42


def test_dependency_graph_circuit_breaker_and_snapshots(tmp_path: Path):
    g = analyze_dependency_graph({"a": ["b", "miss"], "b": ["a"], "c": ["b"]})
    assert "miss" in g["missing_dependencies"]
    assert "a" in g["cycles"] or "b" in g["cycles"]
    assert "b" in g["single_points_of_failure"]
    assert g["healthy"] is False

    cb = CircuitBreaker(max_failures=2)
    assert cb.allow("x") is True
    cb.record_failure("x")
    cb.record_failure("x")
    assert cb.allow("x") is False

    sm = SnapshotManager()
    assert sm.restore("nope", tmp_path / "f")["status"] == "MISSING_SNAPSHOT_ESCALATED"
    meta = sm.create("s1", b"good")
    assert sm.restore("s1", tmp_path / "f", expected_sha="0" * 64)["status"] == "CORRUPT_SNAPSHOT_REJECTED"
    assert sm.restore("s1", tmp_path / "f", expected_sha=meta["sha256"], exec_id="e1")["ok"] is True
    assert sm.restore("s1", tmp_path / "f", expected_sha=meta["sha256"], exec_id="e1")["status"] == "DUPLICATE_ROLLBACK_SKIPPED"


def test_real_python_fastapi_react_and_sqlite_fixtures(tmp_path: Path):
    assert run_python_fixture_test(temp_root=tmp_path)["ok"] is True
    assert run_fastapi_loopback_fixture()["ok"] is True
    assert run_react_build_copy_fixture(temp_root=tmp_path)["ok"] is True
    assert run_sqlite_recovery_fixture(temp_root=tmp_path)["ok"] is True

    pm = evaluate_predictive_maintenance_baseline([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0])
    assert pm["network_world_model_compat"] == "INCOMPATIBLE_FEATURE_SPACE"
    assert pm["zero_padding_allowed"] is False


def test_registry_storage_and_api_auth(tmp_path: Path, monkeypatch):
    apps = build_application_registry()
    rts = probe_runtime_compatibility()
    assert len(apps) == 15 and len(rts) == 15
    pg = next(r for r in rts if r["runtime"] == "PostgreSQL")
    assert pg["status"] in ("POSTGRESQL_UNCONFIGURED", "AUTHORIZED_READ_ONLY")

    repo = ApplicationRecoveryRepository(db_path=tmp_path / "ar.sqlite")
    repo.save_apps(apps)
    assert repo.integrity_check() == "ok"
    assert repo.get_counts()["ar_applications"] == 15

    man = tmp_path / "manifests"
    man.mkdir(parents=True)
    (man / "phase9_12_results.json").write_text(json.dumps({
        "phase": "9.12", "applications": apps, "runtimes": rts,
        "scenarios": [{"id": "AR01", "category": "MEASURED_FIXTURE", "status": "VERIFIED_APPLICATION_FIXTURE_RECOVERY", "duration_ms": 10.0}],
        "metrics": {"total_scenarios": 1}, "dependency_graph": {"healthy": True}, "predictive_maintenance": {"status": "HISTORICAL_TREND_ONLY"},
        "db_integrity": "ok", "db_counts": {},
    }), encoding="utf-8")
    monkeypatch.setenv("TRINETRA_AR_V3_ROOT", str(tmp_path))
    monkeypatch.setenv("TRINETRA_AR_EXPORT_DIR", str(tmp_path / "exp"))
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "ar-test-token-1234567890")

    from configs.api.v3_application_recovery_routes import v3_ar_router
    app = FastAPI()
    app.include_router(v3_ar_router)
    c = TestClient(app)
    hdr = {"X-TRINETRA-Token": "ar-test-token-1234567890"}

    assert c.get("/api/v3/application-recovery/overview").status_code == 200
    assert len(c.get("/api/v3/application-recovery/applications").json()["items"]) == 15
    assert c.get("/api/v3/application-recovery/runtimes").status_code == 200
    assert c.get("/api/v3/application-recovery/scenarios").status_code == 200
    assert c.get("/api/v3/application-recovery/dependencies").status_code == 200
    assert c.get("/api/v3/application-recovery/predictive-maintenance").status_code == 200

    assert c.post("/api/v3/application-recovery/validate-config", json={"fmt": "json", "text": "{}"}).status_code == 401
    assert c.post("/api/v3/application-recovery/validate-config", headers=hdr, json={"fmt": "json", "text": '{"a": 1}'}).json()["valid"] is True
    assert c.get("/api/v3/application-recovery/export/csv").status_code == 401
    assert c.get("/api/v3/application-recovery/export/csv", headers=hdr).status_code == 200
    assert c.post("/api/v3/application-recovery/execute-host").status_code == 401
    assert c.post("/api/v3/application-recovery/execute-host", headers=hdr).status_code == 403
