"""Phase 6.4 Advanced Risk Intelligence Engine & Deterministic Evidence-Backed XAI.

Combines validated predictive and statistical cybersecurity signals without inventing
unobserved MITRE ATT&CK stages, fabricated host attribution, or realized future residuals.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Sequence

import numpy as np

from .alert_policy import AlertLevel, AlertPolicyConfig, AlertPolicyEngine
from .candidate_f import FORBIDDEN_FUTURE_LEAK_KEYS, validate_no_future_leak_keys


CANONICAL_GROUP_SLICES: dict[str, tuple[int, int]] = {
    "continuous": (0, 150),
    "flags": (150, 198),
    "rates_ratios": (198, 264),
    "protocol": (264, 270),
    "metadata": (270, 280),
}


@dataclass(frozen=True)
class RiskIntelligenceInput:
    """Validated causal input contract for a single evaluation step (N=1) or summary."""

    forecast_score: float
    causal_historical_residual: float
    current_attack_prob: float
    multi_horizon_hazard_probs: dict[str, float]  # keys e.g. "30s", "60s", "120s", "300s"
    statistical_classifier_prob: float
    forecast_uncertainty: float
    missing_feature_fraction: float
    domain_compatibility: float
    domain_name: str = "cse18"
    hazard_head_valid: bool = True
    observed_host_criticality: float | None = None  # None when host metadata is unobserved
    feature_group_deltas: dict[str, float] | None = None  # predicted |mu_{t+1} - z_t| per group
    observed_group_deltas: dict[str, float] | None = None  # realized causal |z_t - z_{t-1}| per group
    extra_metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.extra_metadata:
            validate_no_future_leak_keys(self.extra_metadata)


@dataclass
class RiskExplanation:
    """Deterministic evidence-backed explanation strictly grounded in observed signals."""

    contributing_models: list[dict[str, Any]]
    contributing_feature_groups: list[dict[str, Any]]
    observed_vs_predicted_changes: dict[str, float]
    horizon_summary: dict[str, float]
    model_disagreement: float
    missing_evidence_fraction: float
    uncertainty_summary: float
    abstention_reasons: list[str]
    mitre_attribution_note: str = "No external MITRE stage or host attribution claimed without corroborating telemetry."

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RiskIntelligenceOutput:
    """Separated risk intelligence outputs avoiding conflation of anomaly vs attack."""

    current_threat_prob: float
    future_attack_prob: float
    network_anomaly_score: float
    model_disagreement: float
    uncertainty: float
    evidence_reliability: float
    operational_risk: float
    recommended_alert_level: str
    abstention_status: bool
    explanation: RiskExplanation
    predicted_horizon_label: str

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["explanation"] = self.explanation.to_dict()
        return d


def summarize_canonical_group_deltas(
    z_prev: np.ndarray | None,
    z_curr: np.ndarray,
    mu_next: np.ndarray,
    obs_mask: np.ndarray | None = None,
) -> tuple[dict[str, float], dict[str, float]]:
    """Compute per-feature-group observed step change |z_t - z_{t-1}| and forecast change |mu_{t+1} - z_t|."""
    dim = len(z_curr)
    if dim != 280:
        # Native Domain B 65-D summary (exact schema preserved)
        m = np.ones(dim, dtype=bool) if obs_mask is None else (obs_mask > 0.5)
        pred_delta = float(np.mean(np.abs(mu_next[m] - z_curr[m]))) if np.any(m) else 0.0
        obs_delta = float(np.mean(np.abs(z_curr[m] - z_prev[m]))) if (z_prev is not None and np.any(m)) else 0.0
        return (
            {"native_netflow_65d": round(obs_delta, 5)},
            {"native_netflow_65d": round(pred_delta, 5)},
        )

    obs_groups: dict[str, float] = {}
    pred_groups: dict[str, float] = {}
    m = np.ones(280, dtype=bool) if obs_mask is None else (obs_mask > 0.5)
    for gname, (s, e) in CANONICAL_GROUP_SLICES.items():
        gm = m[s:e]
        if not np.any(gm):
            obs_groups[gname] = 0.0
            pred_groups[gname] = 0.0
            continue
        pred_groups[gname] = round(float(np.mean(np.abs(mu_next[s:e][gm] - z_curr[s:e][gm]))), 5)
        obs_groups[gname] = (
            round(float(np.mean(np.abs(z_curr[s:e][gm] - z_prev[s:e][gm]))), 5)
            if z_prev is not None
            else 0.0
        )
    return obs_groups, pred_groups


class AdvancedRiskIntelligenceEngine:
    """Offline, deterministic multi-signal fusion & explainability engine."""

    def __init__(
        self,
        *,
        policy_config: AlertPolicyConfig | None = None,
        disagreement_abstain_thr: float = 0.34,
        missingness_abstain_thr: float = 0.45,
        uncertainty_abstain_thr: float = 5.5,
        min_domain_compat: float = 0.45,
    ) -> None:
        self.policy = AlertPolicyEngine(policy_config or AlertPolicyConfig())
        self.disagreement_abstain_thr = disagreement_abstain_thr
        self.missingness_abstain_thr = missingness_abstain_thr
        self.uncertainty_abstain_thr = uncertainty_abstain_thr
        self.min_domain_compat = min_domain_compat

    def reset(self) -> None:
        self.policy.reset()

    def assess(
        self,
        inp: RiskIntelligenceInput,
        *,
        step_idx: int = 0,
        session_id: str = "default_session",
        calibrated_model_probs: dict[str, float] | None = None,
    ) -> RiskIntelligenceOutput:
        """Evaluate one causal network state step and emit structured risk + explanation."""
        cp = float(np.clip(inp.current_attack_prob, 0.0, 1.0))
        sp = float(np.clip(inp.statistical_classifier_prob, 0.0, 1.0))
        h_vals = {str(k): float(np.clip(v, 0.0, 1.0)) for k, v in inp.multi_horizon_hazard_probs.items()}
        h300 = float(h_vals.get("300s", max(h_vals.values(), default=0.0)))

        # Bounded network anomaly score (strictly distinct from attack probability)
        raw_anom = 0.6 * float(max(0.0, inp.forecast_score)) + 0.4 * float(max(0.0, inp.causal_historical_residual))
        network_anom = float(1.0 / (1.0 + np.exp(-np.clip((raw_anom - 1.0) * 1.15, -20.0, 20.0))))

        experts = [cp, sp, network_anom] + ([h300] if inp.hazard_head_valid else [])
        disagreement = float(np.std(experts))

        mff = float(np.clip(inp.missing_feature_fraction, 0.0, 1.0))
        dcomp = float(np.clip(inp.domain_compatibility, 0.0, 1.0))
        unc = float(max(0.0, inp.forecast_uncertainty))

        # Abstention triggers
        abstention_reasons: list[str] = []
        if disagreement > self.disagreement_abstain_thr:
            abstention_reasons.append(f"HIGH_EXPERT_DISAGREEMENT ({disagreement:.3f} > {self.disagreement_abstain_thr:.2f})")
        if mff > self.missingness_abstain_thr:
            abstention_reasons.append(f"HIGH_MISSING_FEATURES ({mff:.3f} > {self.missingness_abstain_thr:.2f})")
        if unc > self.uncertainty_abstain_thr:
            abstention_reasons.append(f"HIGH_FORECAST_UNCERTAINTY ({unc:.3f} > {self.uncertainty_abstain_thr:.2f})")
        if dcomp < self.min_domain_compat:
            abstention_reasons.append(f"LOW_DOMAIN_COMPATIBILITY ({dcomp:.3f} < {self.min_domain_compat:.2f})")
        abstain = len(abstention_reasons) > 0

        rel_miss = max(0.0, 1.0 - mff / max(self.missingness_abstain_thr, 1e-3))
        rel_dis = max(0.0, 1.0 - disagreement / max(self.disagreement_abstain_thr, 1e-3))
        rel_unc = max(0.0, 1.0 - unc / max(self.uncertainty_abstain_thr, 1e-3))
        evidence_reliability = float(np.clip(0.35 * dcomp + 0.25 * rel_miss + 0.25 * rel_dis + 0.15 * rel_unc, 0.0, 1.0))

        # Separate current vs future threat estimates (optionally overridden by calibrated Candidate F probs)
        if calibrated_model_probs:
            current_prob = float(np.clip(calibrated_model_probs.get("current_threat_prob", cp), 0.0, 1.0))
            future_prob = float(np.clip(calibrated_model_probs.get("future_attack_prob", h300), 0.0, 1.0))
        else:
            current_prob = float(np.clip(0.50 * cp + 0.35 * sp + 0.15 * network_anom, 0.0, 1.0))
            future_prob = (
                float(np.clip(0.60 * h300 + 0.25 * sp + 0.15 * network_anom, 0.0, 1.0))
                if inp.hazard_head_valid
                else float(np.clip(0.50 * sp + 0.30 * cp + 0.20 * network_anom, 0.0, 1.0))
            )

        # Operational risk incorporates observed host criticality ONLY when real metadata is supplied
        base_risk = 0.45 * current_prob + 0.55 * future_prob
        if inp.observed_host_criticality is not None:
            crit = float(np.clip(inp.observed_host_criticality, 0.0, 1.0))
            op_risk = float(np.clip(base_risk * (0.85 + 0.30 * crit), 0.0, 1.0))
        else:
            op_risk = float(np.clip(base_risk, 0.0, 1.0))

        step_dec = self.policy.step(
            step_idx=step_idx,
            session_id=session_id,
            operational_risk=op_risk,
            evidence_reliability=evidence_reliability,
            abstain=abstain,
        )

        # Deterministic model contribution summary
        contrib_models = [
            {"model": "DeepCurrentAttackProb", "score": round(cp, 4), "role": "current_state_discrimination"},
            {"model": "StatisticalBaseline(HistGBDT)", "score": round(sp, 4), "role": "tabular_baseline"},
            {"model": "WorldModelForecastAnomaly", "score": round(network_anom, 4), "role": "dynamics_excursion"},
        ]
        if inp.hazard_head_valid:
            contrib_models.append({"model": "PreOnsetHazardHead(300s)", "score": round(h300, 4), "role": "pre_onset_hazard"})
        else:
            contrib_models.append({"model": "PreOnsetHazardHead", "score": None, "role": "disabled_no_wallclock_labels"})

        # Contributing feature groups ranked strictly by observed/predicted magnitude
        obs_g = inp.observed_group_deltas or {}
        pred_g = inp.feature_group_deltas or {}
        all_g = sorted(set(obs_g.keys()) | set(pred_g.keys()))
        contrib_groups = sorted(
            [
                {
                    "group": g,
                    "observed_delta": round(float(obs_g.get(g, 0.0)), 5),
                    "predicted_delta": round(float(pred_g.get(g, 0.0)), 5),
                    "combined_magnitude": round(float(obs_g.get(g, 0.0)) + float(pred_g.get(g, 0.0)), 5),
                }
                for g in all_g
            ],
            key=lambda x: x["combined_magnitude"],
            reverse=True,
        )

        horizon_label = (
            "pre_onset_multi_horizon_30s_to_300s"
            if inp.hazard_head_valid
            else "current_and_window_index_only_no_wallclock_onset"
        )

        expl = RiskExplanation(
            contributing_models=contrib_models,
            contributing_feature_groups=contrib_groups,
            observed_vs_predicted_changes={
                "forecast_excursion_score": round(float(inp.forecast_score), 5),
                "causal_historical_residual": round(float(inp.causal_historical_residual), 5),
                "mean_observed_group_delta": round(float(np.mean(list(obs_g.values()))) if obs_g else 0.0, 5),
                "mean_predicted_group_delta": round(float(np.mean(list(pred_g.values()))) if pred_g else 0.0, 5),
            },
            horizon_summary=h_vals,
            model_disagreement=round(disagreement, 6),
            missing_evidence_fraction=round(mff, 6),
            uncertainty_summary=round(unc, 6),
            abstention_reasons=abstention_reasons,
        )

        return RiskIntelligenceOutput(
            current_threat_prob=round(current_prob, 6),
            future_attack_prob=round(future_prob, 6),
            network_anomaly_score=round(network_anom, 6),
            model_disagreement=round(disagreement, 6),
            uncertainty=round(unc, 6),
            evidence_reliability=round(evidence_reliability, 6),
            operational_risk=round(op_risk, 6),
            recommended_alert_level=step_dec.alert_level,
            abstention_status=abstain,
            explanation=expl,
            predicted_horizon_label=horizon_label,
        )
