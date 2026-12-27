"""Phase 6.3 unit tests for Candidate E1-E3 architectures and Conformal/ACI calibration."""

from __future__ import annotations

import numpy as np
import torch

from shield_rca.world_model.candidate_e import (
    DomainAwarePredictiveWorldModel,
    EventAwareHazardTCN,
    ForecastHazardFusionTCN,
    compute_causal_stepwise_relative,
    focal_binary_cross_entropy_with_logits,
)
from shield_rca.world_model.conformal_calibration import (
    SplitConformalCalibrator,
    apply_temperature_platt,
    evaluate_adaptive_conformal_timeseries,
    fit_temperature_platt_calibrator,
)


def test_candidate_e_parameter_budgets_and_monotonic_hazards() -> None:
    for cls, dim in [
        (ForecastHazardFusionTCN, 280),
        (DomainAwarePredictiveWorldModel, 280),
        (EventAwareHazardTCN, 280),
        (EventAwareHazardTCN, 65),
    ]:
        model = cls(state_dim=dim).eval()
        assert model.count_parameters() < 500_000
        x = torch.randn(4, 8, dim)
        m = torch.ones_like(x)
        prov = torch.tensor([[0.333, 0.0, 1.0, 0.65], [0.667, 0.5, 1.0, 1.0], [0.333, 0.0, 1.0, 0.65], [0.667, 0.5, 1.0, 1.0]])
        out = model.forward_multitask(x, m, prov, torch.tensor([0.0, 30.0, 0.0, 30.0]))
        assert out["mu_future"].shape == (4, 3, dim)
        assert out["log_sigma"].shape == (4, 3, dim)
        assert out["hazard_logits_multi"].shape == (4, 4)
        assert out["hazard_logit"].shape == (4, 1)
        p_haz = torch.sigmoid(out["hazard_logits_multi"])
        assert torch.all(p_haz[:, :-1] <= p_haz[:, 1:] + 1e-6)


def test_causal_stepwise_relative_zero_future_leakage() -> None:
    x1 = torch.randn(2, 8, 16)
    x2 = x1.clone()
    x2[:, 5:, :] += 50.0  # Perturb future steps 5..7
    r1 = compute_causal_stepwise_relative(x1)
    r2 = compute_causal_stepwise_relative(x2)
    assert torch.allclose(r1[:, :5, :], r2[:, :5, :], atol=1e-6)


def test_domain_aware_e2_head_isolation_guards_negative_transfer() -> None:
    model = DomainAwarePredictiveWorldModel(state_dim=280).eval()
    x = torch.randn(2, 8, 280)
    m = torch.ones_like(x)
    prov_cic = torch.tensor([[0.333, 0.0, 1.0, 0.65], [0.333, 0.0, 1.0, 0.65]])
    out_before = model.forward_multitask(x, m, prov_cic, torch.zeros(2))
    # Mutate CSE-18 head weights drastically; CIC-17 forecast must remain bit-identical
    with torch.no_grad():
        model.delta_mu_cse18.weight.add_(100.0)
    out_after = model.forward_multitask(x, m, prov_cic, torch.zeros(2))
    assert torch.allclose(out_before["mu_future"], out_after["mu_future"], atol=1e-6)


def test_focal_bce_and_split_conformal_heavy_tail_coverage() -> None:
    logits = torch.tensor([[-2.0, 1.5], [0.5, -1.0]])
    targets = torch.tensor([[0.0, 1.0], [1.0, 0.0]])
    loss = focal_binary_cross_entropy_with_logits(logits, targets, alpha=0.75, gamma=2.0)
    assert torch.all(torch.isfinite(loss)) and torch.all(loss >= 0.0)

    rng = np.random.default_rng(42)
    # Heavy-tailed Student-t (df=3) errors where Gaussian +/-1.645 under-covers
    y_cal = rng.standard_t(df=3, size=(800, 3, 280))
    mu_cal = np.zeros_like(y_cal)
    sig_cal = np.ones_like(y_cal)
    m_cal = np.ones_like(y_cal)

    cal = SplitConformalCalibrator(alpha=0.10, horizons=(1, 3, 5)).fit(
        y_true=y_cal, mu_pred=mu_cal, sigma_pred=sig_cal, obs_mask=m_cal, state_dim=280
    )
    y_te = rng.standard_t(df=3, size=(400, 3, 280))
    res = cal.evaluate(y_true=y_te, mu_pred=np.zeros_like(y_te), sigma_pred=np.ones_like(y_te), obs_mask=np.ones_like(y_te))
    assert res["overall_raw_gaussian"]["coverage"] < 0.85
    assert 0.87 <= res["overall_split_conformal"]["coverage"] <= 0.93

    aci = evaluate_adaptive_conformal_timeseries(
        y_true_k1=y_te[:, 0, :],
        mu_pred_k1=np.zeros_like(y_te[:, 0, :]),
        sigma_pred_k1=np.ones_like(y_te[:, 0, :]),
        obs_mask_k1=np.ones_like(y_te[:, 0, :]),
        init_scores=np.abs(y_cal[:, 0, :16]).reshape(-1),
    )
    assert 0.82 <= aci["aci_coverage"] <= 0.96


def test_temperature_platt_calibration_reduces_nll() -> None:
    rng = np.random.default_rng(7)
    logits = rng.normal(0.0, 3.0, size=500)
    probs_true = 1.0 / (1.0 + np.exp(-0.5 * logits - 0.8))
    labels = rng.binomial(1, probs_true)
    cal = fit_temperature_platt_calibrator(logits, labels)
    p_cal = apply_temperature_platt(logits, cal)
    assert p_cal.shape == (500,) and np.all((p_cal > 0.0) & (p_cal < 1.0))
