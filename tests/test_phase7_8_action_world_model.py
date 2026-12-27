"""Phase 7.8 Automated Test Suite — Action-Conditioned World Model & Cyber Digital Twin."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "configs") not in sys.path:
    sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v2.action_world_model import (
    ActionWorldModelService,
    ActionWorldModelStore,
    CyberDigitalTwinState,
    DefensiveActionType,
    EvidenceClass,
    RecommendationClass,
    classify_recommendation,
    compare_counterfactual_actions,
    evaluate_baselines_and_ablation,
    export_experience_schema,
    export_twin_schema,
    run_paired_experiments,
    split_by_episode_group,
)


def test_schemas_and_missing_state_masks(tmp_path: Path) -> None:
    s1 = export_twin_schema(tmp_path / "twin.json")
    s2 = export_experience_schema(tmp_path / "exp.json")
    assert s1["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert s2["$schema"] == "https://json-schema.org/draft/2020-12/schema"

    empty = CyberDigitalTwinState()
    vals, mask = empty.to_feature_vector()
    assert len(vals) == 8 and all(m is False for m in mask)
    rec = classify_recommendation(empty, DefensiveActionType.APPLICATION_RECOVERY)
    assert rec["classification"] == RecommendationClass.INSUFFICIENT_EVIDENCE.value


def test_paired_experiments_leakage_free_split_and_ablation(tmp_path: Path) -> None:
    records = run_paired_experiments(n_seeds=8)
    assert len(records) == 128  # 8 scenarios * 8 seeds * 2 (control + intervention)
    # Check Scenario H labeled UNSUPPORTED_ACTION
    h_recs = [r for r in records if r.scenario_id == "SCEN_H_UNSUPPORTED" and r.action != DefensiveActionType.NO_ACTION]
    assert all(r.evidence_class == EvidenceClass.UNSUPPORTED_ACTION for r in h_recs)

    train, test = split_by_episode_group(records)
    assert len({r.episode_id for r in train} & {r.episode_id for r in test}) == 0

    metrics = evaluate_baselines_and_ablation(records)
    assert metrics["episode_overlap_count"] == 0
    # State+action model must strictly outperform persistence on paired lab outcomes
    assert metrics["b2_state_plus_action"]["mae"] < metrics["b0_persistence"]["mae"]
    assert metrics["b2_state_plus_action"]["mae"] < metrics["b2_state_only_ablation"]["mae"]

    svc = ActionWorldModelService(store=ActionWorldModelStore(tmp_path / "awm.db"))
    out = svc.run_lab_and_evaluate(n_seeds=4)
    assert out["records_generated"] == 64
    assert svc.store.integrity_check() == "ok"


def test_unsupported_action_abstention_and_comparator() -> None:
    full_state = CyberDigitalTwinState()
    full_state.network.peer_reachable = 1.0
    full_state.endpoint.app_healthy = 0.0
    full_state.endpoint.service_available = 1.0
    full_state.endpoint.config_aligned = 1.0
    full_state.endpoint.file_integrity_ok = 1.0
    full_state.security.contained = 0.0
    full_state.security.vuln_present = 0.0
    full_state.security.backup_verified = 1.0

    comps = compare_counterfactual_actions(
        full_state,
        [DefensiveActionType.APPLICATION_RECOVERY, DefensiveActionType.FIREWALL_POLICY_CHANGE],
    )
    assert comps[0]["action"] == "NO_ACTION"
    fw = next(c for c in comps if c["action"] == "FIREWALL_POLICY_CHANGE")
    assert fw["recommendation_class"] == RecommendationClass.UNSUPPORTED_ACTION.value
    assert fw["guardian_eligible"] is False
    assert all(c["host_execution_enabled"] is False for c in comps)


def test_api_routes_auth_and_overview(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TRINETRA_AWM_DB_PATH", str(tmp_path / "api_awm.db"))
    import shield_rca.v2.action_world_model.service as svc_mod
    svc_mod._singleton_awm = None

    from api.main import app
    client = TestClient(app)

    ov = client.get("/api/v1/action-world-model/overview")
    assert ov.status_code == 200
    body = ov.json()
    assert body["safe_mode"] is True
    assert body["research_only"] is True
    assert body["autonomous_execution_enabled"] is False
    assert body["legacy_280d_model_modified"] is False

    for path, payload in (
        ("/api/v1/action-world-model/lab/run", {"n_seeds": 2}),
        ("/api/v1/action-world-model/compare", {"state": {}, "actions": ["NO_ACTION"]}),
    ):
        resp = client.post(path, json=payload)
        assert resp.status_code == 401, f"Expected 401 for unauthenticated POST {path}, got {resp.status_code}"


def test_all_nine_protected_artifacts_match_manifest() -> None:
    manifest = json.loads((ROOT / "docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json").read_text(encoding="utf-8"))
    entries = manifest["protected_artifacts"]
    assert len(entries) == 9
    for rel, meta in entries.items():
        actual = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        assert actual == meta["sha256"], f"Protected artifact mismatch: {rel}"
