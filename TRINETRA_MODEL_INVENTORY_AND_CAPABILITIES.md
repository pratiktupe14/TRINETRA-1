# TRINETRA Model Inventory & Capabilities Report (Phase 6.9.1)

Source of truth: [`TRINETRA_RESEARCH_MODEL_REGISTRY.json`](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_RESEARCH_MODEL_REGISTRY.json) generated from `src/shield_rca/world_model/research_registry.py`.
Total registered models: **26** | Artifacts verified present on disk: **26/26** | Promoted experimental models: **0**.

## 1. Active Production Model (Strictly Frozen & Unmodified)
- **`prod_world_model`** (`StateResidualDynamicsModel`, 280-D): `artifacts/world_model/best_model.pt` (`SHA-256: 78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4`), scaler `artifacts/world_model/state_scaler.joblib` (`05c489b7c02ec778657299f566e755c31a002b208fab299ec8a1579f14d83952`).
- Role: Active production continuous dynamics forecaster (`k=1,3,5` at `49.45 ms` p50 measured pipeline latency) feeding `PredictiveRiskEstimator`, `AttackStageMapper`, `PredictiveTriggerGate`, and `MultiSignalCorrelationEngine`.

## 2. Unpromoted Shadow / Research Families (`UNPROMOTED_RESEARCH` / `SHADOW_ONLY`)
All 25 experimental/baseline entries remain unpromoted and cannot trigger automated containment:
- **Candidate C (1)**: `cand_c_temporal_residual` (`TemporalContextResidualModel_T8_S280`, `77ecac27...`) — shadow-evaluated only; lower k=1 MAE than production but insufficient protocol-C ROC-AUC discrimination. Now cleanly loadable inside `ShadowIntelligenceService`.
- **Candidate D (4)**: `D1_cicids2017` (`e86c909a...`), `D2_cse_cicids2018` (`cd83af8f...`), `D3_joint_domain_a` (`4bc15784...`), `D4_ctu13_domain_b` (`5ee6bdc4...`) — domain-separated 280-D Domain A & 65-D Domain B TCNs.
- **Candidate E (7)**: `E1_cic17_fusion`, `E2_cse18_hazard`, `E2_domain_aware_joint_ep1`, `E2_domain_aware_joint_completed`, `E3_wbce_ctu13`, `E3_focal_ctu13`, `E3_cost_ctu13`, plus calibration wrapper `E2_calibrated_fixed_d2`.
- **Candidate F (4)**: `F1_FusionMLP`, `F2_LogReg`, `F2_GBDT`, `F3_MoE` — 16-D calibrated fusion stackers & mixture-of-experts with missingness/uncertainty abstention.
- **Statistical Baseline (1)**: `Stat_HistGBDT_Baselines` (`dim=560` tabular reference).
- **Candidate G (7)**: `G1_calibrated_baseline`, `G2_cic17`, `G2_cse18`, `G2_joint_domain_a`, `G2_ctu13` (65-D), `G3_joint_domain_a`, `G3_cse18_transfer`, `G3_ctu13` (65-D). Note: Exact schema separation enforces 280-D Domain A vs 65-D CTU-13 Domain B boundaries, and `G3_joint_domain_a` now runs inside `ShadowIntelligenceService` with OOD/domain-shift abstention verified in Scenario S12 (`AlertLevel.INSUFFICIENT_EVIDENCE`).
