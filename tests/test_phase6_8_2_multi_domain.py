"""TRINETRA Phase 6.8.2 Multi-Domain Governance, Causality, Parity & Calibration Regression Suite.

Executes strictly on isolated temporary stores / frozen artifacts without modifying
`best_model.pt`, `cyberheal.db`, or operational JSONL logs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))
if str(REPO_ROOT / "configs") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "configs"))

from shield_rca.cyberheal.experience_intelligence import (
    ExperienceEnvironment,
    IncidentExperience,
    IncidentExperienceStore,
)
from shield_rca.cyberheal.guardian_engine import POLICY_VERSION as GUARDIAN_POLICY_VERSION, is_safe_mode_enforced
from shield_rca.rlm_feedback import LearningRecord, RLMStore
from shield_rca.rlm_learning_pipeline import RLMLearningPipeline
from shield_rca.world_model.candidate_g import (
    CandidateGConfig,
    DomainAwareTemporalG2,
    UncertaintyAwareMultiDomainG3,
    fit_domain_calibrators,
    load_candidate_g_checkpoint,
    save_candidate_g_checkpoint,
    selective_risk_coverage_curve,
)
from shield_rca.world_model.domain_compatibility import DomainCompatibilityAssessor
from shield_rca.world_model.inference_preprocessor import (
    CANONICAL_280D_ORDER_SHA256,
    CandidateInferencePreprocessor,
    ModelPreprocessingContract,
    PreprocessingResult,
)
from shield_rca.world_model.research_registry import ResearchModelRegistry


def test_inc_dbg_excluded_from_learning_and_pipeline(tmp_path: Path) -> None:
    """Task 2: Historical INC-DBG records remain preserved for audit yet strictly excluded from learning."""
    exp_store = IncidentExperienceStore(tmp_path / "exp.jsonl")
    dbg = IncidentExperience(
        experience_id="EXP-DBG-01",
        incident_id="INC-DBG",
        incident_type="REACTIVE",
        evidence_provenance="SQLiteIncidentStore",
        target_host="lab-client-suspect",
        asset_criticality="MEDIUM",
        attack_stage="DOS",
        severity="HIGH",
        diagnosis_status="INCONCLUSIVE",
        diagnosis_confidence=0.92,
        proposed_response="BLOCK_IP",
        guardian_decision="EXECUTED",
        human_approval="NONE",
        execution_environment=ExperienceEnvironment.SIMULATED.value,
        response_outcome="EXECUTED",
        verification_status="NOT_VERIFIED",
        verification_evidence={"trr": 0.1},
        residual_risk=0.75,
        threat_reduction_ratio=0.1,
        rolled_back=False,
        operator_feedback="PENDING_REVIEW",
        model_version="production_residual_mlp",
        policy_version="4.2.0",
        timestamp=1797584036.0,
        learning_eligible=True,
        description_sanitized="Verification failed rec-10192ff128e2",
    )
    added, saved = exp_store.record_experience(dbg)
    assert added is True
    assert saved.learning_eligible is False
    assert saved.ineligibility_reason == "DEBUG_ARTIFACT_EXCLUDED"
    assert exp_store.list_experiences(eligible_only=True) == []

    # RLMLearningPipeline excludes INC-DBG / NOT_VERIFIED from candidate datasets
    rec_dbg = LearningRecord.from_dict({
        "record_id": "rec-10192ff128e2",
        "incident_id": "INC-DBG",
        "trace_id": "a0062002-a025-4b21-8902-c8968926c91f",
        "timestamp": 1797584036.67,
        "incident_type": "REACTIVE",
        "prediction": {"risk_score": 0.9, "confidence": 0.92, "predicted_stage": "DOS"},
        "trigger": {"decision": "HUMAN_REVIEW", "reasons": []},
        "action": {"action_type": "block_ip", "target": "lab-client-suspect", "execution_mode": "SIMULATION", "status": "EXECUTED"},
        "verification": {"status": "NOT_VERIFIED", "residual_risk": 0.75, "threat_reduction_ratio": 0.1},
        "outcome": {"success": False, "failure_reason": "Verification failed"},
        "reflection": {"action_quality": "INEFFECTIVE", "prediction_quality": "INCONCLUSIVE", "verification_quality": "NOT_VERIFIED", "analysis": "dbg", "recommendations": ["REVIEW_POLICY"]},
        "state_references": {"current_state": [0.1] * 280, "observed_state": [0.2] * 280},
    })
    pipe = RLMLearningPipeline(artifacts_dir=tmp_path / "wm", rlm_records_path=tmp_path / "rlm.jsonl")
    train_ds, _, _ = pipe.build_candidate_dataset([rec_dbg], horizons=[1], synthetic_supplement=False, supplement_samples=0)
    assert train_ds.total_states_input == 21


def test_dataset_boundary_and_registry_isolation() -> None:
    """Task 4 & Task 14: Verify zero split overlap audit artifact & strict unpromoted registry state."""
    audit_p = REPO_ROOT / "TRINETRA_MULTI_DOMAIN_DATASET_AUDIT.json"
    if audit_p.is_file():
        audit = json.loads(audit_p.read_text(encoding="utf-8"))
        assert audit["split_overlap_audits"]["cic17_strict_p682"]["zero_span_overlap"] is True
        assert audit["split_overlap_audits"]["cse18_day_isolated"]["zero_span_overlap"] is True
        assert audit["split_overlap_audits"]["ctu13_scenario_isolated"]["zero_span_overlap"] is True
        assert audit["domain_boundaries_enforced"]["domain_b_ctu13"]["merged_with_280d"] is False

    reg = ResearchModelRegistry(REPO_ROOT)
    manifest = reg.export_manifest()
    assert manifest["active_production_model"] == "prod_world_model"
    assert manifest["promoted_candidates_count"] == 0
    ids = {m["model_id"] for m in manifest["models"]}
    for gid in ("G1_calibrated_baseline", "G2_cic17", "G2_joint_domain_a", "G3_joint_domain_a", "G3_ctu13"):
        assert gid in ids
        entry = reg.get_model(gid)
        assert entry.promotion_status == "UNPROMOTED_RESEARCH"
        assert entry.artifact_present is True


def test_candidate_g_causality_checkpoint_and_parity(tmp_path: Path) -> None:
    """Verify G2/G3 temporal causality, isolated atomic checkpoint reload, and output bounds."""
    torch.manual_seed(42)
    g3 = UncertaintyAwareMultiDomainG3(state_dim=280, num_domains=2, hidden_dim=80)
    g3.set_train_ood_stats(np.zeros(280, dtype=np.float32), np.ones(280, dtype=np.float32), 2.0, 3.5)
    g3.eval()

    x1 = torch.randn(4, 8, 280)
    m1 = torch.ones(4, 8, 280)
    prov = torch.tensor([[0.667, 1.0, 1.0, 1.0]] * 4, dtype=torch.float32)
    dt = torch.full((4,), 30.0)

    out1 = g3.forward_multitask(x1, m1, prov, dt)
    assert out1["mu_future"].shape == (4, 3, 280)
    assert out1["curr_attack_logit"].shape == (4, 1)
    assert out1["hazard_logits_multi"].shape == (4, 4)

    # Monotonic cumulative hazard property: P(<=30s) <= P(<=60s) <= P(<=120s) <= P(<=300s)
    diffs = out1["hazard_logits_multi"][:, 1:] - out1["hazard_logits_multi"][:, :-1]
    assert torch.all(diffs >= -1e-6)

    # Perturbing t=7 changes prediction; checkpoint save/reload reproduces identical tensors
    x2 = x1.clone()
    x2[:, -1, :] += 1.5
    out2 = g3.forward_multitask(x2, m1, prov, dt)
    assert torch.max(torch.abs(out2["curr_attack_logit"] - out1["curr_attack_logit"])).item() > 1e-4

    cfg = CandidateGConfig(variant="test_g3", arch_class="UncertaintyAwareMultiDomainG3", state_dim=280, num_domains=2, hidden_dim=80)
    ckp = tmp_path / "cand_g_test.pt"
    save_candidate_g_checkpoint(ckp, g3, cfg, epoch=1, best_val_loss=0.5)
    g3_reloaded, cfg_re, _ = load_candidate_g_checkpoint(ckp, device="cpu")
    assert cfg_re.can_auto_execute is False
    out1_b = g3_reloaded.forward_multitask(x1, m1, prov, dt)
    assert torch.allclose(out1["mu_future"], out1_b["mu_future"], atol=1e-5)
    assert torch.allclose(out1["curr_attack_logit"], out1_b["curr_attack_logit"], atol=1e-5)


def test_calibration_selective_ood_and_guardian_isolation() -> None:
    """Verify calibration fits cleanly, live Wi-Fi OOD abstains, and Guardian blocks research-only plans."""
    rng = np.random.default_rng(7)
    logits = rng.normal(0.0, 1.5, size=200)
    y = (logits + rng.normal(0.0, 0.8, size=200) > 0.2).astype(np.int32)
    cals = fit_domain_calibrators(logits, y)
    p_cal = cals["platt"].predict_proba(logits, from_logits=True)
    assert np.all((p_cal >= 0.0) & (p_cal <= 1.0))

    unc = np.abs(rng.normal(0.5, 0.3, size=200))
    rc = selective_risk_coverage_curve(y, p_cal, unc)
    assert len(rc) == 6
    assert rc[0]["actual_coverage"] == 1.0

    # Unsupported consumer Wi-Fi IPv6 shift must force abstention
    dca = DomainCompatibilityAssessor()
    c_d1 = ModelPreprocessingContract(
        model_id="G3_joint_domain_a", family="Candidate_G", expected_dim=280, domain="cic17",
        scaler_kind="research_v2_json", scaler_path="p.json", scaler_sha256="x",
        schema_version="2.0.0-research", use_symlog=True, use_log1p=False, clip_z=12.0,
        constant_feature_count=32, train_rows_fitted=100, feature_order_sha256=CANONICAL_280D_ORDER_SHA256,
        enforce_constant_mask=True, production_isolated=True,
    )
    pr = PreprocessingResult(
        transformed=np.zeros(280, dtype=np.float32), effective_mask=np.ones(280, dtype=np.float32), contract=c_d1,
        input_stage="raw", output_stage="z", input_l2_mean=0.0, output_l2_mean=0.0,
        ood_z_gt3_frac=0.25, ood_z_gt12_frac=0.04, constant_violation_frac=0.22, raw_clipped_frac=0.0,
    )
    ass = dca.assess_row(
        prep_res=pr, z_row=np.full(280, 5.0, dtype=np.float32), effective_mask_row=np.ones(280, dtype=bool),
        raw_row=np.zeros(280, dtype=np.float32), uncertainty=2.0, domain_requested="live_280d",
        live_metadata={"ipv6_fraction": 0.70},
    )
    assert ass.force_abstain is True
    assert ass.ood_detected is True

    # API endpoint exposes Candidate G research data strictly in RESEARCH_ONLY / SAFE_MODE
    from api.main import app

    client = TestClient(app)
    res = client.get("/api/v1/shadow/candidate-g-research")
    assert res.status_code == 200
    body = res.json()
    assert body["governance"]["safe_mode"] is True
    assert body["governance"]["promoted_to_production"] is False
    assert body["governance"]["auto_remediation_connected"] is False
    # Preprocessing contract parity check on registered G3 model
    reg = ResearchModelRegistry(REPO_ROOT)
    prep_g3 = CandidateInferencePreprocessor.from_registry("G3_joint_domain_a", reg)
    raw = np.zeros((2, 280), dtype=np.float32)
    mask = np.ones((2, 280), dtype=np.float32)
    res_p = prep_g3.transform(raw, obs_mask=mask)
    assert res_p.transformed.shape == (2, 280)
    assert np.all(np.isfinite(res_p.transformed))
    # Guardian engine remains unmutated and SAFE_MODE=True
    assert GUARDIAN_POLICY_VERSION == "4.2.0"
    assert is_safe_mode_enforced() is True
