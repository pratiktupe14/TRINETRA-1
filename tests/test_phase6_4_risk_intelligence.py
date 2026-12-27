"""Phase 6.4 Unit & Integration Tests: Risk Intelligence, Candidate F, Calibration, Policy & Offline Sim."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from shield_rca.safe_remediation import RemediationActionType
from shield_rca.world_model.alert_policy import (
    AlertLevel,
    AlertPolicyConfig,
    AlertPolicyEngine,
    evaluate_policy_kpis,
)
from shield_rca.world_model.candidate_f import (
    CalibratedWeightedFusion,
    RiskStackingFusion,
    UncertaintyAwareMoE,
    build_fusion_matrix,
    validate_no_future_leak_keys,
)
from shield_rca.world_model.offline_cyberheal_sim import OfflineCyberHealSimHarness
from shield_rca.world_model.probability_calibration import (
    DomainSpecificCalibrator,
    IsotonicCalibrator,
    PlattCalibrator,
    TemperatureCalibrator,
    compute_calibration_metrics,
    evaluate_causal_aci_with_resets,
    safe_roc_pr_with_ci,
)
from shield_rca.world_model.risk_intelligence import (
    AdvancedRiskIntelligenceEngine,
    RiskIntelligenceInput,
    summarize_canonical_group_deltas,
)


def test_realized_future_leak_rejected() -> None:
    with pytest.raises(ValueError, match="CAUSAL VIOLATION"):
        validate_no_future_leak_keys({"realized_future_residual": 0.42})

    with pytest.raises(ValueError, match="CAUSAL VIOLATION"):
        RiskIntelligenceInput(
            forecast_score=1.2,
            causal_historical_residual=0.3,
            current_attack_prob=0.5,
            multi_horizon_hazard_probs={"30s": 0.2, "60s": 0.3, "120s": 0.4, "300s": 0.5},
            statistical_classifier_prob=0.5,
            forecast_uncertainty=1.0,
            missing_feature_fraction=0.0,
            domain_compatibility=1.0,
            extra_metadata={"realized_k1_error": 0.9},
        )


def test_probability_calibrators_reduce_brier_and_ece() -> None:
    rng = np.random.default_rng(123)
    logits = rng.normal(0.0, 2.5, size=1200)
    # Deliberately overconfident raw probs (miscalibrated temperature=0.35)
    raw_probs = 1.0 / (1.0 + np.exp(-logits))
    true_probs = 1.0 / (1.0 + np.exp(-0.45 * logits - 0.6))
    y = rng.binomial(1, true_probs)

    p_tr, p_te = raw_probs[:600], raw_probs[600:]
    y_tr, y_te = y[:600], y[600:]

    raw_metrics = compute_calibration_metrics(y_te, p_te)
    for cal_cls in (TemperatureCalibrator, PlattCalibrator, IsotonicCalibrator):
        cal = cal_cls().fit(p_tr, y_tr)
        p_cal = cal.predict_proba(p_te)
        m_cal = compute_calibration_metrics(y_te, p_cal)
        assert m_cal["brier"] < raw_metrics["brier"]
        assert m_cal["ece"] < raw_metrics["ece"]

    dom_cal = DomainSpecificCalibrator(method="platt").fit(
        p_tr, y_tr, ["cse18"] * 300 + ["ctu13"] * 300
    )
    p_dom = dom_cal.predict_proba(p_te, ["cse18"] * 300 + ["ctu13"] * 300)
    assert np.all(np.isfinite(p_dom))
    ci = safe_roc_pr_with_ci(y_te, p_dom, n_boot=50, seed=42)
    assert ci["roc_auc"]["ci_low"] <= ci["roc_auc"]["point"] <= ci["roc_auc"]["ci_high"]


def test_causal_aci_resets_strictly_at_session_boundaries() -> None:
    rng = np.random.default_rng(7)
    n = 160
    y = rng.normal(0.0, 1.0, size=(n, 16))
    mu = np.zeros_like(y)
    sig = np.ones_like(y)
    # Perturb session 0 heavily so alpha_t adapts down; session 1 is independent clean Gaussian
    y[:80] *= 3.5
    sids = ["sess_A"] * 80 + ["sess_B"] * 80
    res = evaluate_causal_aci_with_resets(
        y_true=y,
        mu_pred=mu,
        sigma_pred=sig,
        obs_mask=np.ones_like(y),
        session_ids=sids,
        horizon_delay_steps=3,
        alpha=0.10,
    )
    assert res["session_resets"] == 1
    assert res["causal_zero_future_leakage"] is True
    assert 0.65 <= res["aci_coverage"] <= 0.99


def test_alert_policy_persistence_dedup_hysteresis_and_kpis() -> None:
    cfg = AlertPolicyConfig(high_threshold=0.70, persistence_steps=2, cooldown_steps=3, hysteresis_exit_ratio=0.85)
    eng = AlertPolicyEngine(cfg)
    # Single spike -> does NOT trigger High-risk warning
    d0 = eng.step(step_idx=0, session_id="s1", operational_risk=0.75)
    assert d0.alert_level != AlertLevel.HIGH_RISK_WARNING.value
    # Drop back -> streak weakens; then two consecutive high scores -> warning + cooldown active
    eng.step(step_idx=1, session_id="s1", operational_risk=0.20)
    eng.step(step_idx=2, session_id="s1", operational_risk=0.78)
    d3 = eng.step(step_idx=3, session_id="s1", operational_risk=0.80)
    assert d3.alert_level == AlertLevel.HIGH_RISK_WARNING.value
    assert d3.emitted_new_warning is True
    # Hysteresis: 0.62 >= 0.70 * 0.85 (0.595) stays active, but warning emission is deduplicated by cooldown
    d4 = eng.step(step_idx=4, session_id="s1", operational_risk=0.62)
    assert d4.alert_level == AlertLevel.HIGH_RISK_WARNING.value
    assert d4.suppressed_by_dedup is True

    # Session reset isolates next session cleanly
    d5 = eng.step(step_idx=5, session_id="s2", operational_risk=0.10)
    assert d5.alert_level == AlertLevel.NORMAL.value
    assert d5.active_state is False

    # Multi-FPR KPI check
    risk = np.array([0.1, 0.12, 0.85, 0.88, 0.90, 0.15, 0.08, 0.11, 0.82, 0.84])
    yt = np.array([0, 0, 1, 1, 1, 0, 0, 0, 1, 1])
    eids = np.array([0, 0, 10, 10, 10, 0, 0, 0, 11, 11])
    tto = np.array([0, 0, 90, 60, 30, 0, 0, 0, 60, 0], dtype=float)
    kpis = evaluate_policy_kpis(
        y_true=yt,
        operational_risk=risk,
        session_ids=["s1"] * len(risk),
        event_uid=eids,
        time_to_onset=tto,
        benign_calib_scores=np.array([0.05, 0.10, 0.20, 0.30, 0.40]),
    )
    assert "fpr_1pct" in kpis["operating_points"]
    assert "fpr_5pct" in kpis["operating_points"]


def test_candidate_f_models_and_risk_intelligence_abstention() -> None:
    rng = np.random.default_rng(99)
    n = 300
    yc = rng.integers(0, 2, size=n)
    yf = yc.copy()
    sig = yc * 1.4 + rng.normal(0.0, 0.5, size=n)
    cp = 1.0 / (1.0 + np.exp(-sig))
    sp = 1.0 / (1.0 + np.exp(-0.9 * sig + 0.1))
    hm = np.column_stack([cp * 0.5, cp * 0.7, cp * 0.85, np.clip(cp * 0.95, 0.01, 0.99)])
    doms = ["cse18"] * 200 + ["ctu13"] * 100
    X, exp_m, _ = build_fusion_matrix(
        forecast_score=np.abs(sig) + 0.4,
        causal_hist_residual=np.abs(rng.normal(0.5, 0.2, size=n)),
        current_attack_prob=cp,
        hazard_multi=hm,
        stat_clf_prob=sp,
        forecast_uncertainty=np.full(n, 1.2),
        missing_feature_fraction=np.zeros(n),
        domain_compatibility=np.ones(n),
        domains=doms,
    )
    f1 = CalibratedWeightedFusion().fit(
        experts=exp_m, forecast_score=X[:, 0], y_current=yc, y_future=yf, elig_future=np.ones(n), domains=doms
    )
    out1 = f1.predict(experts=exp_m, forecast_score=X[:, 0], domains=doms)
    assert np.all((out1["current_threat_prob"] > 0) & (out1["current_threat_prob"] < 1))

    f2 = RiskStackingFusion(variant="logreg").fit(X=X, y_current=yc, y_future=yf, elig_future=np.ones(n), domains=doms)
    out2 = f2.predict(X=X, domains=doms)
    assert out2["future_attack_prob"].shape == (n,)

    f3 = UncertaintyAwareMoE().fit(X=X, experts=exp_m, y_current=yc, y_future=yf, elig_future=np.ones(n), domains=doms)
    # Inject severe missingness to confirm F3 abstention gate triggers cleanly
    X_bad = X[:5].copy()
    X_bad[:, 9] = 0.80
    out3 = f3.predict(X=X_bad, experts=exp_m[:5], domains=doms[:5])
    assert bool(np.all(out3["abstention_mask"]))

    # Engine abstention + deterministic XAI test
    z_prev = np.zeros(280)
    z_curr = np.ones(280) * 0.2
    mu_next = np.ones(280) * 0.9
    obs_g, pred_g = summarize_canonical_group_deltas(z_prev, z_curr, mu_next)
    assert "continuous" in obs_g and "rates_ratios" in pred_g

    eng = AdvancedRiskIntelligenceEngine()
    res = eng.assess(
        RiskIntelligenceInput(
            forecast_score=1.4,
            causal_historical_residual=0.5,
            current_attack_prob=0.92,
            multi_horizon_hazard_probs={"30s": 0.05, "60s": 0.08, "120s": 0.10, "300s": 0.12},
            statistical_classifier_prob=0.05,  # Strong disagreement triggers abstention
            forecast_uncertainty=1.5,
            missing_feature_fraction=0.05,
            domain_compatibility=1.0,
            feature_group_deltas=pred_g,
            observed_group_deltas=obs_g,
        )
    )
    assert res.abstention_status is True
    assert res.recommended_alert_level == AlertLevel.INSUFFICIENT_EVIDENCE.value
    assert len(res.explanation.abstention_reasons) >= 1


def test_offline_cyberheal_sim_harness_isolated_temp_db(tmp_path: Path) -> None:
    db_file = tmp_path / "sim_test.db"
    harness = OfflineCyberHealSimHarness(db_file)
    eng = AdvancedRiskIntelligenceEngine(policy_config=AlertPolicyConfig(high_threshold=0.55, persistence_steps=1))

    # 1. Valid high-risk approved flow -> verified simulated
    out_hi = eng.assess(
        RiskIntelligenceInput(
            forecast_score=2.2,
            causal_historical_residual=1.1,
            current_attack_prob=0.88,
            multi_horizon_hazard_probs={"30s": 0.72, "60s": 0.78, "120s": 0.83, "300s": 0.87},
            statistical_classifier_prob=0.82,
            forecast_uncertainty=1.3,
            missing_feature_fraction=0.02,
            domain_compatibility=1.0,
        ),
        step_idx=0,
        session_id="sim_s1",
    )
    r1 = harness.run_scenario(
        scenario_name="ValidApprovedRateLimit",
        risk_out=out_hi,
        target_ip="10.20.30.40",
        proposed_action=RemediationActionType.RATE_LIMIT_IP,
        human_decision="APPROVED",
        post_risk_after=0.10,
    )
    assert r1.guardian_decision == "REQUIRE_HUMAN_APPROVAL"
    assert r1.simulation_status == "COMPLETED_SIMULATED"
    assert r1.verification_status == "VERIFIED"
    assert r1.audit_chain_valid is True

    # 2. Protected CRITICAL asset quarantine -> blocked by Guardian
    r2 = harness.run_scenario(
        scenario_name="ProtectedAssetQuarantine",
        risk_out=out_hi,
        target_ip="10.20.0.10",
        proposed_action=RemediationActionType.QUARANTINE_SERVICE,
        human_decision="APPROVED",
    )
    assert r2.guardian_decision == "PROTECTED_ASSET"
    assert r2.simulation_status == "BLOCKED_BY_GUARDIAN"

    # 3. Verification failed -> simulated rollback executed
    r3 = harness.run_scenario(
        scenario_name="VerificationFailRollback",
        risk_out=out_hi,
        target_ip="10.20.30.40",
        proposed_action=RemediationActionType.RATE_LIMIT_IP,
        human_decision="APPROVED",
        post_risk_after=0.75,
        observation_ts=10_000_000.0,  # Distinct time bucket so new incident is created
    )
    assert r3.verification_status == "NOT_VERIFIED"
    assert r3.rollback_status == "ROLLED_BACK_SIMULATED"
    assert r3.audit_chain_valid is True
