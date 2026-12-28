"""Focused automated test suite for TRINETRA v3.0 Phase 9.0B Core Foundation."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "configs"))

from shield_rca.v3.contracts import (
    DefensiveIntervention,
    EvidenceOrigin,
    RecoveryOutcome,
)
from shield_rca.v3.core.capabilities import build_capability_registry
from shield_rca.v3.core.config import load_v3_config, redact_sensitive_mapping
from shield_rca.v3.core.exceptions import (
    V3AuthorizationError,
    V3ConfigError,
    V3PathSecurityError,
    V3ProtectedPathError,
)
from shield_rca.v3.core.feature_flags import get_feature_flags
from shield_rca.v3.core.paths import V3PathManager
from shield_rca.v3.core.resources import V3ResourceManager
from shield_rca.v3.datasets.discovery import discover_dataset_files
from shield_rca.v3.datasets.integrity import verify_single_file
from shield_rca.v3.datasets.registry import V3DatasetRegistryService
from shield_rca.v3.governance.safety_bridge import V3SafetyBridge
from shield_rca.v3.infrastructure.runtime import reset_v3_runtime_for_tests


def test_config_validation_precedence_and_redaction(tmp_path: Path):
    ds = tmp_path / "ds"
    ds.mkdir()
    cfg = load_v3_config(
        environ={
            "TRINETRA_DATASET_ROOT": str(ds),
            "TRINETRA_V3_RESOURCE_PROFILE": "DATASET_DISCOVERY",
            "SAFE_MODE": "false",
        },
        overrides={"TRINETRA_V3_RESOURCE_PROFILE": "LIGHTWEIGHT_DEVELOPMENT"},
    )
    assert cfg.safe_mode is True
    assert cfg.host_execution_disabled is True
    assert cfg.autonomous_production_remediation is False
    assert cfg.resource_profile == "LIGHTWEIGHT_DEVELOPMENT"
    assert any("SAFE_MODE=false" in w for w in cfg.warnings)

    with pytest.raises(V3ConfigError):
        load_v3_config(environ={"TRINETRA_V3_RESOURCE_PROFILE": "NON_EXISTENT"})

    with pytest.raises(V3ConfigError):
        load_v3_config(environ={"TRINETRA_V3_ENABLED": "maybe"})

    red = redact_sensitive_mapping({"operator_token": "abc", "nested": {"api_key": "xyz", "ok": 1}})
    assert red["operator_token"] == "[REDACTED]"
    assert red["nested"]["api_key"] == "[REDACTED]"
    assert red["nested"]["ok"] == 1


def test_path_manager_traversal_readonly_and_protected_guards(tmp_path: Path):
    ds = tmp_path / "dataset"
    data = tmp_path / "v3_data"
    backup = tmp_path / "backups"
    ds.mkdir()
    data.mkdir()
    backup.mkdir()
    cfg = load_v3_config(
        environ={
            "TRINETRA_DATASET_ROOT": str(ds),
            "TRINETRA_V3_DATA_ROOT": str(data),
            "TRINETRA_BACKUP_ROOT": str(backup),
        }
    )
    pm = V3PathManager(cfg)
    assert pm.resolve_under_root("dataset", "01_network_security").parent == ds.resolve()

    with pytest.raises(V3PathSecurityError):
        pm.resolve_under_root("dataset", "../escape.txt")
    with pytest.raises(V3PathSecurityError):
        pm.resolve_under_root("v3_data", str(tmp_path / "abs.txt"))
    with pytest.raises(V3ProtectedPathError):
        pm.resolve_under_root("dataset", "raw.csv", for_write=True)
    with pytest.raises(V3ProtectedPathError):
        pm.resolve_under_root("backup", "snap.db", for_write=True)
    with pytest.raises(V3ProtectedPathError):
        pm.resolve_under_root("v3_data", ".env", for_write=True)
    with pytest.raises(V3ProtectedPathError):
        pm.resolve_under_root("v3_data", ".git/config", for_write=True)

    existing = data / "out.json"
    existing.write_text("{}", encoding="utf-8")
    with pytest.raises(V3PathSecurityError):
        pm.resolve_under_root("v3_data", "out.json", for_write=True, must_not_exist=True)


def test_registry_discovery_and_integrity_checks(tmp_path: Path):
    ds = tmp_path / "dataset"
    (ds / "03_system_intelligence/loghub_test").mkdir(parents=True)
    (ds / "99_unclassified").mkdir(parents=True)
    (ds / "13_reports/pre_phase9_final").mkdir(parents=True)
    (ds / "07_detection_rules/elastic").mkdir(parents=True)

    good_zip = ds / "03_system_intelligence/loghub_test/sample.zip"
    with zipfile.ZipFile(good_zip, "w") as z:
        z.writestr("a.log", "INFO ok\n")

    html_fake = ds / "03_system_intelligence/loghub_test/fake.csv"
    html_fake.write_text("<!DOCTYPE html><html><body>404</body></html>", encoding="utf-8")

    crdl = ds / "07_detection_rules/elastic/Unconfirmed 1.crdownload"
    crdl.write_bytes(b"partial")

    (ds / "99_unclassified/noise.css").write_text("body{}", encoding="utf-8")

    bad_zip = ds / "03_system_intelligence/loghub_test/bad.zip"
    bad_zip.write_bytes(b"not a zip file")

    reg_payload = {
        "datasets": [
            {
                "dataset_id": "loghub_test",
                "dataset_name": "LogHub Test",
                "category": "03_system_intelligence",
                "organized_path": "03_system_intelligence/loghub_test/sample.zip",
                "file_format": "ZIP",
                "file_size_bytes": good_zip.stat().st_size,
                "verification_status": "FULL_7Z_CRC_VERIFIED",
                "training_eligible": False,
                "validation_eligible": True,
                "intended_module": "OS Diagnostics",
            },
            {
                "dataset_id": "sigma_hq",
                "dataset_name": "SigmaHQ",
                "category": "07_detection_rules",
                "organized_path": "07_detection_rules/sigma",
                "verification_status": "MISSING_EMPTY_FOLDER",
            },
            {
                "dataset_id": "defensive_intervention",
                "dataset_name": "Defensive Intervention",
                "category": "08_defensive_intervention",
                "organized_path": "08_defensive_intervention",
                "verification_status": "PLANNED_NOT_GENERATED",
            },
        ]
    }
    (ds / "13_reports/pre_phase9_final/TRINETRA_V3_FINAL_DATASET_REGISTRY.json").write_text(
        json.dumps(reg_payload), encoding="utf-8"
    )

    disc = discover_dataset_files(ds)
    assert disc["quarantined_files"] == 1
    assert len(disc["unconfirmed_downloads"]) == 1
    assert all("99_unclassified" not in f["relative_path"] for f in disc["files"])

    v_good = verify_single_file(good_zip, "sample.zip")
    assert v_good["archive_crc_status"] == "HEADER_OK"
    v_bad = verify_single_file(bad_zip, "bad.zip")
    assert v_bad["status"] == "CORRUPTED"
    v_html = verify_single_file(html_fake, "fake.csv")
    assert v_html["html_error_page"] is True and v_html["status"] == "QUARANTINED"
    v_crdl = verify_single_file(crdl, "Unconfirmed 1.crdownload")
    assert v_crdl["status"] == "UNCONFIRMED_DOWNLOAD"

    cfg = load_v3_config(environ={"TRINETRA_DATASET_ROOT": str(ds)})
    svc = V3DatasetRegistryService(cfg)
    summary = svc.get_summary()
    assert summary["recognized_datasets"] == 3
    assert summary["verified_datasets"] == 1
    assert summary["missing_datasets"] == 1
    assert summary["planned_datasets"] == 1
    assert svc.list_datasets(search="sigma")["total"] == 1


def test_resource_manager_profiles_and_hysteresis(tmp_path: Path):
    cfg = load_v3_config(environ={"TRINETRA_DATASET_ROOT": str(tmp_path)})
    rm = V3ResourceManager(cfg)
    low_snap = {
        "measured_at": "2026-12-28T00:00:00Z",
        "available_ram_gb": 1.2,
        "system_drive_free_gb": 8.0,
        "dataset_drive_free_gb": 50.0,
        "gpu": {"available": False},
        "virtualization_enabled": False,
    }
    assert rm.evaluate_profile("GPU_MODEL_TRAINING", low_snap)["decision"] == "BLOCKED_LOW_STORAGE"
    vm_dec = rm.evaluate_profile("ISOLATED_VM_LAB", low_snap)
    assert vm_dec["decision"] == "BLOCKED_LOW_STORAGE"
    assert "RAM" in vm_dec["reason"] and "System drive free" in vm_dec["reason"]
    assert rm.evaluate_profile("LIGHTWEIGHT_DEVELOPMENT", low_snap)["decision"] == "READY"

    ok_snap = dict(low_snap, available_ram_gb=8.0, system_drive_free_gb=25.0, gpu={"available": True}, virtualization_enabled=True)
    # Hysteresis immediately after block -> PAUSED_RESOURCE_GUARD
    assert rm.evaluate_profile("GPU_MODEL_TRAINING", ok_snap)["decision"] == "PAUSED_RESOURCE_GUARD"


def test_contracts_capabilities_flags_and_governance():
    now = datetime.now(timezone.utc)
    ok_int = DefensiveIntervention(
        intervention_id="int-1",
        episode_id="ep-1",
        timestamp=now,
        environment_type="DISPOSABLE_FIXTURE",
        evidence_origin=EvidenceOrigin.CONTROLLED_FIXTURE,
        state_before={"health": 0.4},
        incident_type="SERVICE_DEGRADED",
        verified_root_cause="fixture_crash",
        proposed_action="RESTART_SERVICE",
        action_taken="RESTART_SERVICE",
        guardian_decision={"allowed": True},
    )
    assert ok_int.evidence_origin == EvidenceOrigin.CONTROLLED_FIXTURE

    with pytest.raises(ValidationError):
        DefensiveIntervention(
            intervention_id="int-2",
            episode_id="ep-2",
            timestamp=now,
            environment_type="PHYSICAL_HOST",
            evidence_origin=EvidenceOrigin.SIMULATED,
            state_before={},
            incident_type="X",
            verified_root_cause="Y",
            proposed_action="BLOCK",
            action_taken="BLOCK",
            guardian_decision={"allowed": False},
        )

    with pytest.raises(ValidationError):
        RecoveryOutcome(
            recovery_id="rec-1",
            intervention_id="int-1",
            episode_id="ep-1",
            recovery_action="RESTART_SERVICE",
            health_before=0.3,
            health_after=0.95,
            recovery_duration_ms=120.0,
            service_availability=1.0,
            integrity_status="OK",
            verification_status="VERIFIED",
            recovery_outcome="VERIFIED_RECOVERED",
            evidence_origin=EvidenceOrigin.SIMULATED,
        )

    caps = build_capability_registry(dataset_root_available=True, gpu_available=True, system_free_gb=8.7, virtualization_enabled=False)
    cap_map = {c["capability_id"]: c["availability"] for c in caps}
    assert cap_map["cap_firewall_protect"] == "HOST_DISABLED"
    assert cap_map["cap_action_world_model"] == "RESOURCE_BLOCKED"
    assert cap_map["cap_lab_infrastructure"] == "RESOURCE_BLOCKED"

    cfg = load_v3_config()
    flags = {f.flag_id: f for f in get_feature_flags(cfg)}
    assert flags["v3_host_remediation"].enabled is False
    assert flags["v3_level4_autonomy"].enabled is False

    bridge = V3SafetyBridge(cfg)
    with pytest.raises(V3AuthorizationError):
        bridge.check_permission("checksum_verification", operator_authenticated=False)
    assert bridge.check_permission("read_config", operator_authenticated=False)["status"] == "ALLOWED"


def test_foundation_api_auth_pagination_and_isolation(tmp_path: Path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "test-v3-operator-token-90b")
    cfg = load_v3_config(environ={"TRINETRA_DATASET_ROOT": str(tmp_path)})
    reset_v3_runtime_for_tests(cfg)

    from api.v3_foundation_routes import v3_foundation_router

    app = FastAPI()
    app.include_router(v3_foundation_router)
    client = TestClient(app)

    assert client.get("/api/v3/foundation/version").status_code == 200
    assert client.get("/api/v3/foundation/health").status_code == 200
    assert client.get("/api/v3/foundation/config-summary").status_code == 200
    assert client.get("/api/v3/foundation/resources").status_code == 200
    assert client.get("/api/v3/foundation/resource-profiles").status_code == 200
    assert client.get("/api/v3/foundation/capabilities").status_code == 200
    assert client.get("/api/v3/foundation/feature-flags").status_code == 200
    assert client.get("/api/v3/foundation/storage").status_code == 200
    assert client.get("/api/v3/foundation/datasets/summary").status_code == 200
    assert client.get("/api/v3/foundation/datasets").status_code == 200
    assert client.get("/api/v3/foundation/datasets/does_not_exist").status_code == 404
    assert client.get("/api/v3/foundation/jobs").status_code == 200

    # Unauthorized mutation rejected
    assert client.post("/api/v3/foundation/datasets/refresh").status_code == 401
    assert client.post("/api/v3/foundation/datasets/verify").status_code == 401
    assert client.post("/api/v3/foundation/jobs/missing/cancel").status_code == 401

    # Authorized cancel of unknown job -> 404
    hdr = {"X-TRINETRA-Token": "test-v3-operator-token-90b"}
    assert client.post("/api/v3/foundation/jobs/missing/cancel", headers=hdr).status_code == 404

    # 17th route: events feed + pagination/filtering bounds
    ev_resp = client.get("/api/v3/foundation/events?limit=10")
    assert ev_resp.status_code == 200 and "items" in ev_resp.json()
    assert client.get("/api/v3/foundation/datasets?page=1&page_size=5&category=NETWORK_SECURITY").status_code == 200
    assert client.get("/api/v3/foundation/capabilities?availability=HOST_DISABLED").json()["total"] >= 2
    assert len(client.get("/api/v3/foundation/storage").json()["adapters"]) == 8


def test_expanded_edge_cases_jobs_and_contracts(tmp_path: Path):
    import threading
    import time
    from shield_rca.v3.core.exceptions import V3JobError

    # 1. Missing dataset root returns clean empty summary without crashing
    missing_cfg = load_v3_config(environ={"TRINETRA_DATASET_ROOT": str(tmp_path / "does_not_exist")})
    missing_svc = V3DatasetRegistryService(missing_cfg)
    assert missing_svc.get_summary()["registry_status"] == "MISSING"
    assert missing_svc.list_datasets()["total"] == 0

    # 2. Empty file & stale SHA-256 checksum detection
    empty_f = tmp_path / "empty.csv"
    empty_f.write_bytes(b"")
    assert verify_single_file(empty_f, "empty.csv")["empty_file"] is True

    valid_f = tmp_path / "ok.txt"
    valid_f.write_text("hello", encoding="utf-8")
    stale = verify_single_file(valid_f, "ok.txt", expected_sha256="0" * 64)
    assert stale["status"] == "STALE_MANIFEST" and stale["checksum_match"] is False

    # 3. GPU unavailable fallback & resource guard decisions
    rm = V3ResourceManager(missing_cfg)
    no_gpu = {
        "measured_at": "2026-12-28T00:00:00Z",
        "available_ram_gb": 12.0,
        "system_drive_free_gb": 40.0,
        "dataset_drive_free_gb": 100.0,
        "gpu": {"available": False},
        "virtualization_enabled": None,
    }
    assert rm.evaluate_profile("GPU_MODEL_TRAINING", no_gpu)["decision"] == "BLOCKED_GPU_UNAVAILABLE"
    assert rm.evaluate_profile("ISOLATED_VM_LAB", no_gpu)["decision"] == "DEGRADED"
    assert rm.evaluate_profile("NO_SUCH_PROFILE", no_gpu)["decision"] == "UNKNOWN"

    # 4. Concurrent duplicate job prevention & cancellation
    rt = reset_v3_runtime_for_tests(load_v3_config(environ={"TRINETRA_DATASET_ROOT": str(tmp_path)}))
    gate = threading.Event()

    def _blocker(ev: threading.Event, job: dict) -> None:
        while not ev.is_set() and not gate.is_set():
            time.sleep(0.02)

    j1 = rt._start_bounded_job("dataset_verify", _blocker)
    with pytest.raises(V3JobError):
        rt._start_bounded_job("dataset_verify", _blocker)
    c1 = rt.cancel_job(j1["job_id"])
    assert c1["status"] in {"CANCELLING", "CANCELLED"}
    gate.set()
    time.sleep(0.1)
    assert rt.get_job(j1["job_id"])["status"] == "CANCELLED"

    # 5. Terminal job history bounded to <= 100
    for i in range(105):
        rt._jobs[f"old_{i}"] = {
            "job_id": f"old_{i}",
            "job_type": "t",
            "status": "COMPLETED",
            "created_at": f"2026-12-28T00:00:{i%60:02d}Z",
        }
    j_last = rt._start_bounded_job("dataset_refresh", lambda ev, job: None)
    time.sleep(0.05)
    assert len(rt._jobs) <= 101

    # 6. Contract edge cases: AUTHORIZED_ENDPOINT needs approval_reference; rollback_required needs non-default status
    now = datetime.now(timezone.utc)
    with pytest.raises(ValidationError):
        DefensiveIntervention(
            intervention_id="i-auth",
            episode_id="ep-auth",
            timestamp=now,
            environment_type="AUTHORIZED_ENDPOINT",
            evidence_origin=EvidenceOrigin.AUTHORIZED_ENDPOINT,
            state_before={},
            incident_type="X",
            verified_root_cause="Y",
            proposed_action="A",
            action_taken="A",
            approval_reference=None,
            guardian_decision={"allowed": True},
        )
    with pytest.raises(ValidationError):
        RecoveryOutcome(
            recovery_id="r-rb",
            intervention_id="i-1",
            episode_id="ep-1",
            recovery_action="A",
            health_before=0.2,
            health_after=0.2,
            recovery_duration_ms=10.0,
            service_availability=0.5,
            integrity_status="OK",
            verification_status="FAILED",
            recovery_outcome="ROLLED_BACK",
            rollback_required=True,
            rollback_status="NOT_REQUIRED",
            evidence_origin=EvidenceOrigin.CONTROLLED_FIXTURE,
        )

    # 7. Event logger redacts secrets
    evt = rt.events.emit(
        severity="INFO",
        component="test",
        event_type="auth_check",
        status="OK",
        details={"operator_token": "super-secret", "safe": 1},
    )
    assert evt["details"]["operator_token"] == "[REDACTED]"
    assert evt["details"]["safe"] == 1

