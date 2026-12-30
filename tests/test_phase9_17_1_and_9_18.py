"""Focused regression tests for Phase 9.17.1 reconciliation + Phase 9.18 model governance."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from shield_rca.v3.model_governance.config import DataQualityStatus, DriftType, PromotionState
from shield_rca.v3.model_governance.experiments_ml01_ml80 import run_ml01_to_ml80
from shield_rca.v3.model_governance.learning_and_bridges import (
    audit_intervention_and_recovery_datasets,
    create_training_proposal,
    evaluate_promotion_policy,
    run_federated_simulation,
    run_incremental_learning_experiment,
)
from shield_rca.v3.model_governance.monitoring_and_eval import (
    assess_ood_and_abstention,
    compare_champion_challenger,
    evaluate_early_warnings,
    monitor_drift,
    run_calibration_experiment,
)
from shield_rca.v3.model_governance.registry_and_lineage import (
    build_feature_registry,
    discover_existing_models,
    validate_data_quality,
    validate_feature_matrix,
    validate_sbom_export,
    verify_protected_artifacts,
)
from shield_rca.v3.model_governance.storage_and_service import (
    MlgRepository,
    reconcile_phase9_17_1_domains,
)


def test_phase9_17_1_reconciliation_and_protected_artifacts() -> None:
    rec = reconcile_phase9_17_1_domains()
    assert rec["total_domains"] == 11
    assert rec["seed_entities"] == 14
    assert rec["seed_relationships"] == 13
    prot = verify_protected_artifacts()
    assert prot["ok"] is True
    assert prot["matched"] == 9
    sbom = validate_sbom_export({"bomFormat": "CycloneDX", "specVersion": "1.5", "components": [{"name": "numpy", "version": "2.0"}]}, "cyclonedx")
    assert sbom["structural_valid"] is True
    assert sbom["jsonschema_contract_valid"] is True
    assert sbom["external_official_schema_cached"] is False


def test_phase9_18_registry_idempotency_and_features(tmp_path: Path) -> None:
    models = [m.model_dump() for m in discover_existing_models()]
    assert len(models) >= 50
    repo = MlgRepository(db_path=tmp_path / "mlg_test.sqlite")
    r1 = repo.register_models_idempotent(models)
    r2 = repo.register_models_idempotent(models)
    assert r1["inserted"] == len(models)
    assert r2["inserted"] == 0
    assert repo.integrity_check() == "ok"
    freg = build_feature_registry()
    assert {freg[k].dim for k in freg} == {280, 65, 31, 78, 18}
    bad = validate_feature_matrix("network_state_280d", np.zeros((5, 65)))
    assert bad["valid"] is False
    assert bad["zero_padding_allowed"] is False


def test_phase9_18_quality_drift_calibration_and_governance(tmp_path: Path) -> None:
    rng = np.random.default_rng(7)
    X_ref = rng.normal(0.0, 1.0, (100, 8))
    X_sh = rng.normal(2.5, 1.5, (100, 8))
    assert validate_data_quality("leak", X_ref, train_max_ts=10.0, val_min_ts=5.0).status == DataQualityStatus.REJECTED
    assert monitor_drift(report_id="d", model_id="m", X_ref=X_ref, X_cur=X_sh, labels_available=False).drift_type == DriftType.DATA_DRIFT
    assert monitor_drift(report_id="c", model_id="m", X_ref=X_ref, X_cur=X_sh, err_ref=np.zeros(100), err_cur=np.ones(100), labels_available=True).drift_type == DriftType.POSSIBLE_CONCEPT_DRIFT
    assert assess_ood_and_abstention(X_ref, X_sh * 3.0)["abstained"] > 0
    assert evaluate_early_warnings([(20, 30)], [15])["early_warnings"] == 1
    y = rng.integers(0, 2, 120)
    cp = np.clip(0.85 - 0.7 * y[:60], 0.05, 0.95)
    tp = np.clip(0.85 - 0.7 * y[60:], 0.05, 0.95)
    cal = run_calibration_experiment(cp, y[:60], tp, y[60:])
    assert cal["fit_on_test"] is False
    assert cal["logistic_platt"]["ece"] < cal["raw"]["ece"]
    assert compare_champion_challenger([{"model_id": "a", "mae": 1.0}, {"model_id": "b", "mae": 1.00001}])["decision"] == "TIE"

    prop = create_training_proposal(proposal_id="p1", target_model_id="m1", dataset_id="d1", feature_contract="network_state_280d", trigger_reason="DATA_DRIFT", quality_status=DataQualityStatus.PASS)
    assert prop.auto_started is False
    prod_dec = evaluate_promotion_policy(model_id="m1", checksum_valid=True, feature_contract_valid=True, lineage_complete=True, improvement_vs_persistence_pct=30.0, calibration_checked=True, guardian_approved=True, human_reviewed=True, target_scope="PRODUCTION")
    assert prod_dec.production_promotion_blocked is True
    assert prod_dec.to_state == PromotionState.REJECTED
    inc = run_incremental_learning_experiment()
    assert inc["protected_model_modified"] is False
    fed = run_federated_simulation((3,))
    assert fed[0]["differential_privacy"] is False
    iv = audit_intervention_and_recovery_datasets()
    assert iv["action_conditioned_status"] == "INSUFFICIENT_INTERVENTION_EVIDENCE"


def test_phase9_18_ml01_to_ml80_zero_failures() -> None:
    res = run_ml01_to_ml80()
    assert res["metrics"]["total_experiments"] == 80
    assert res["metrics"]["failed"] == 0
    assert res["metrics"]["operational_model_overwrites"] == 0
    assert res["metrics"]["automatic_production_promotions"] == 0
