"""Focused unit, persistence, interactive workflow, auth, abstention & safety tests for Phases 9.9G & 9.10.1."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shield_rca.v3.cyberheal_orchestration.interactive_store import InteractiveWorkflowStore
from shield_rca.v3.unified_predictive_intelligence.config import DecisionStatus, DistributionStatus
from shield_rca.v3.unified_predictive_intelligence.engine import (
    CentralModelEntry,
    UnifiedPredictionEvidence,
    build_decision_packet,
    check_feature_compatibility,
    prevent_circular_promotion,
)
from shield_rca.v3.unified_predictive_intelligence.storage_and_service import UnifiedIntelligenceRepository


def test_upi_contracts_abstention_expiry_and_no_zero_pad(tmp_path: Path):
    now = time.time()
    ev_shift = UnifiedPredictionEvidence(
        prediction_id="p1", source_domain="PWM", source_namespace="cse18",
        model_id="m1", model_version="1", dataset_version="v1",
        observation_cutoff=now - 5, prediction_time=now, forecast_horizon=10,
        risk_estimate=0.9, uncertainty=0.1, distribution_status=DistributionStatus.SEVERE_SHIFT,
        expires_at=now + 60,
    )
    pkt = build_decision_packet(prediction=ev_shift, candidate_actions=["OBSERVE"], now=now)
    assert pkt["decision_status"] == DecisionStatus.ABSTAINED.value
    assert pkt["promoted_to_observed"] is False
    assert "NO_ACTION" in pkt["candidate_actions"]

    ev_exp = ev_shift.model_copy(update={"distribution_status": DistributionStatus.IN_DISTRIBUTION, "expires_at": now - 1})
    assert build_decision_packet(prediction=ev_exp, candidate_actions=[], now=now)["decision_status"] == DecisionStatus.ABSTAINED.value

    ev_fake = ev_shift.model_copy(update={"evidence_class": "OBSERVED"})
    assert prevent_circular_promotion(ev_fake).evidence_class == "PREDICTED"

    m1 = CentralModelEntry(model_id="a", group="g", arch="x", domain="d", feature_contract="280D")
    m2 = CentralModelEntry(model_id="b", group="g", arch="x", domain="d", feature_contract="15D")
    chk = check_feature_compatibility(m1, m2)
    assert chk["compatible"] is False and chk["zero_padding_allowed"] is False

    repo = UnifiedIntelligenceRepository(db_path=tmp_path / "upi.sqlite")
    repo.save_models([m1.model_dump()])
    repo.save_decisions([pkt])
    assert repo.integrity_check() == "ok"
    assert repo.get_counts()["upi_models"] == 1


def test_interactive_store_persistence_approval_revoke_and_rollback(tmp_path: Path):
    db = tmp_path / "cho_i.sqlite"
    s1 = InteractiveWorkflowStore(db_path=db)

    # 1. Create -> Approve -> Execute -> Verify
    w1 = s1.create(scenario_id="F05", action_id="RESTORE_FIXTURE_BACKUP")
    assert w1["state"] == "AWAITING_APPROVAL"
    with pytest.raises(PermissionError):
        s1.approve(w1["workflow_id"], operator="GuardianAgent")
    with pytest.raises(PermissionError):
        s1.approve(w1["workflow_id"], operator="FORGED")
    s1.approve(w1["workflow_id"], operator="op_lab")
    done1 = s1.execute_fixture(w1["workflow_id"])
    assert done1["verification_result"] == "VERIFIED_FIXTURE_RECOVERY"
    assert done1["state"] == "COMPLETED"

    # 2. Approve -> Revoke -> Execution denied!
    w2 = s1.create(scenario_id="F02", action_id="RESTORE_FIXTURE_CONFIGURATION")
    s1.approve(w2["workflow_id"], operator="op_lab")
    s1.revoke(w2["workflow_id"], operator="op_lab")
    with pytest.raises(PermissionError, match="EXECUTION_DENIED"):
        s1.execute_fixture(w2["workflow_id"])

    # 3. Verification failure -> Rollback verified
    w3 = s1.create(scenario_id="F04", action_id="RESTORE_FIXTURE_BACKUP")
    s1.approve(w3["workflow_id"], operator="op_lab")
    f3 = s1.execute_fixture(w3["workflow_id"], force_verify_fail=True)
    assert f3["state"] == "ROLLBACK_REQUIRED"
    rb3 = s1.rollback(w3["workflow_id"], operator="op_lab")
    assert rb3["verification_result"] == "ROLLBACK_VERIFIED"

    # 4. Unsupported action rejected immediately
    w4 = s1.create(scenario_id="F05", action_id="HOST_FIREWALL_WIPE")
    assert w4["guardian_decision"] == "UNSUPPORTED_ACTION" and w4["state"] == "REJECTED"

    # 5. Restart persistence check (fresh instance reading same SQLite WAL!)
    s2 = InteractiveWorkflowStore(db_path=db)
    ids = {x["workflow_id"] for x in s2.list_all()}
    assert {w1["workflow_id"], w2["workflow_id"], w3["workflow_id"], w4["workflow_id"]} <= ids


def test_upi_and_interactive_cho_api_routes(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "p9101-token-1234567890")
    monkeypatch.setenv("TRINETRA_CHO_DB_PATH", str(tmp_path / "cho.sqlite"))
    man = tmp_path / "manifests"
    man.mkdir(parents=True)
    (man / "phase9_9g_results.json").write_text(json.dumps({
        "phase": "9.9G", "model_registry": [{"model_id": "m1", "group": "g", "arch": "a", "domain": "d", "feature_contract": "15D", "lifecycle": "EVALUATED", "checkpoint_sha256": "abc"}],
        "decision_packets": [], "feature_compatibility_checks": [], "experiments_a_to_z": [], "db_integrity": "ok", "db_counts": {},
    }), encoding="utf-8")
    monkeypatch.setenv("TRINETRA_UPI_V3_ROOT", str(tmp_path))
    monkeypatch.setenv("TRINETRA_UPI_EXPORT_DIR", str(tmp_path / "exp"))

    from configs.api.v3_predictive_intelligence_routes import v3_upi_router
    from configs.api.v3_cyberheal_orchestration_routes import v3_cho_router

    app = FastAPI()
    app.include_router(v3_upi_router)
    app.include_router(v3_cho_router)
    c = TestClient(app)
    hdr = {"X-TRINETRA-Token": "p9101-token-1234567890"}

    assert c.get("/api/v3/predictive-intelligence/overview").status_code == 200
    assert c.get("/api/v3/predictive-intelligence/export/csv").status_code == 401
    assert c.get("/api/v3/predictive-intelligence/export/csv", headers=hdr).status_code == 200

    # Interactive create requires auth (401)
    assert c.post("/api/v3/cyberheal-orchestration/interactive/create", json={"scenario_id": "F05", "action_id": "RESTORE_FIXTURE_BACKUP"}).status_code == 401
    r = c.post("/api/v3/cyberheal-orchestration/interactive/create", headers=hdr, json={"scenario_id": "F05", "action_id": "RESTORE_FIXTURE_BACKUP"})
    assert r.status_code == 200
    wf_id = r.json()["workflow_id"]
    assert c.post(f"/api/v3/cyberheal-orchestration/interactive/{wf_id}/approve", headers=hdr, json={"operator": "op_test"}).status_code == 200
    rx = c.post(f"/api/v3/cyberheal-orchestration/interactive/{wf_id}/execute-fixture", headers=hdr, json={"operator": "op_test"})
    assert rx.status_code == 200 and rx.json()["verification_result"] == "VERIFIED_FIXTURE_RECOVERY"
    # Host execution strictly blocked!
    assert c.post("/api/v3/cyberheal-orchestration/execute-host").status_code == 401
    assert c.post("/api/v3/cyberheal-orchestration/execute-host", headers=hdr).status_code == 403
