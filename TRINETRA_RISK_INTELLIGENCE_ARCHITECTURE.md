# TRINETRA — Phase 6.4 Advanced Risk Intelligence Architecture

**Module Location:** `src/shield_rca/world_model/` (isolated research modules; `SAFE_MODE=True`, zero wiring into live `PredictiveTriggerGate` or `ExecutorAgent`).  
**Verification Tests:** `tests/test_phase6_4_risk_intelligence.py` (6/6 passed).

---

## 1. Architectural Separation of Concerns

TRINETRA Phase 6.4 strictly separates four distinct security quantities that were previously conflated in scalar anomaly/risk scores:

| Output Field | Mathematical Meaning | Model Source | Never Conflated With |
|---|---|---|---|
| `current_threat_prob` | $P(Y_{\text{curr}}(t)=1 \mid \mathcal{H}_t)$ | Calibrated active attack classifiers (`E1`/`E2`/`E3`/`HistGBDT`/`F1–F3`) | Pre-onset future risk |
| `future_attack_prob` | $P(\text{onset} \in (t, t+H] \mid \mathcal{H}_t)$ | Monotone hazard heads (`E2`/`E3`, valid wall-clock domains only) & F1–F3 | Current flow label |
| `network_anomaly_score` | Sigmoid-normalized state excursion $\lVert \hat{\mu}_{t+1|t} - z_t \rVert$ & causal past residual | World Model `D1–D4` forecast dynamics | Supervised threat probability |
| `evidence_reliability` & `abstention_status` | Data completeness, domain compatibility, expert agreement & OOD distance | `UncertaintyAwareMoE` (`F3`) + `AdvancedRiskIntelligenceEngine` | Forced confident prediction |

---

## 2. Validated Causal Inputs & Anti-Leakage Guards

Implemented in [candidate_f.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/candidate_f.py) (`build_fusion_matrix`, `validate_no_future_leak_keys`) and [risk_intelligence.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/risk_intelligence.py) (`RiskIntelligenceInput`):

1. `forecast_score`: Causal predicted state jump $\lVert \hat{\mu}_{t+1|t} - z_t \rVert_1$.
2. `causal_hist_residual`: Matured one-step-earlier prediction error $\lVert z_t - \hat{\mu}_{t|t-1} \rVert_1$ computed ONLY when anchor $t-1$ immediately precedes $t$ in the same session. Any key matching `FORBIDDEN_FUTURE_LEAK_KEYS` (`realized_future_residual`, `realized_k1_error`, etc.) raises `ValueError("CAUSAL VIOLATION ...")`.
3. `current_attack_prob`: Deep current-attack sigmoid probability.
4. `multi_horizon_hazard_probs`: `30s`, `60s`, `120s`, `300s` cumulative monotone probabilities (`hazard_head_valid=False` disables hazard supervision/attribution on timestamp-less datasets such as `CIC-IDS2017`).
5. `statistical_classifier_prob`: Tabular `HistGradientBoostingClassifier` trained strictly on `tr` causal `[z_t, z_t - z_{t-1}]` features.
6. `forecast_uncertainty`: Predicted aleatoric scale $\sigma_{t+1|t}$ paired with causal session-reset ACI (`evaluate_causal_aci_with_resets`).
7. `missing_feature_fraction`: Exact `1 - mean(obs_mask)` across the 8-step window.
8. `domain_compatibility`: Explicit domain compatibility score ($\in [0, 1]$).
9. `observed_host_criticality`: Optional (`None` by default; modulates `operational_risk` only when real observed asset metadata exists).

---

## 3. Candidate F Fusion Ensemble (`F1`, `F2`, `F3`)

All Candidate F models are persisted strictly under `artifacts/world_model/candidates/candidate_f/candidate_f_bundle.pkl` (`RESEARCH_ONLY_UNPROMOTED`) and fit **exclusively on chronological held-out calibration splits (`*_calib`)**:

- **Candidate F1 (`CalibratedWeightedFusion`):** Optimizes Brier-minimized L2-regularized simplex weights over 4 causal experts (`cp`, `haz_300`, `stat_clf_prob`, bounded `anom_prob`) per domain, wrapped in `DomainSpecificCalibrator(method="platt")`.
- **Candidate F2 (`RiskStackingFusion` — `logreg` & `gbdt`):** Two-head regularized stacking meta-learners (`StandardScaler` + L2 `LogisticRegression`, and `HistGradientBoostingClassifier(max_depth=3, max_iter=90, min_samples_leaf=30, l2_regularization=3.0)`) on the 16-D `FUSION_FEATURE_NAMES` matrix (`current` head and `future` head fit separately on eligible calibration rows).
- **Candidate F3 (`UncertaintyAwareMoE`):** Domain- and quality-conditioned gating network adjusting expert weights dynamically by `missing_feature_fraction`, `domain_compatibility`, `hazard_head_valid`, and `forecast_uncertainty`, computing out-of-distribution Z-distance, `evidence_reliability`, and triggering `abstention_status = True` (`Insufficient evidence`) when disagreement $> 0.34$, missingness $> 0.45$, OOD distance $> 4.5$, or compatibility $< 0.45$.

---

## 4. Calibration, Causal Decision Policy & Deterministic XAI

- **Calibration Suite (`probability_calibration.py`):** Implements `TemperatureCalibrator`, `PlattCalibrator`, `IsotonicCalibrator`, `DomainSpecificCalibrator`, `compute_calibration_metrics` (Brier, NLL, ECE, MCE, reliability bins), stratified bootstrap / Wilson 95% CIs, and `evaluate_causal_aci_with_resets` (session-boundary resets + delayed horizon maturity).
- **Decision Policy (`alert_policy.py`):** Implements `AlertPolicyEngine` with six states (`Normal`, `Observe`, `Investigate`, `Elevated risk`, `High-risk warning`, `Insufficient evidence`), persistence steps (`persistence_steps=2`), hysteresis (`hysteresis_exit_ratio=0.85`), cooldown deduplication (`cooldown_steps=4`), session-boundary resets, and benign-calibrated FPR cutoffs (`1%`, `2%`, `5%`).
- **Deterministic XAI (`risk_intelligence.py`):** `RiskExplanation` reports ranked contributing models, canonical feature group deltas (`continuous`, `flags`, `rates_ratios`, `protocol`, `metadata` for 280-D; `native_netflow_65d` for 65-D), observed vs predicted step changes, horizon validity scope, expert disagreement, missingness, uncertainty, and explicit abstention reasons — never fabricating MITRE ATT&CK stages or unobserved host attribution.
