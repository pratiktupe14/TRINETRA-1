# TRINETRA — Scientific Metrics Provenance Report

**Phase:** 6.5 — Controlled Shadow Intelligence Integration  
**Purpose:** Maintain strict traceability of every dataset, split, checkpoint, calibration curve, and performance metric surfaced in TRINETRA's APIs (`/api/v1/shadow/*`) and SOC UI.

---

## 1. Authoritative Registry & Provenance Inventory

All metrics derive exclusively from verified local artifacts (`TRINETRA_RESEARCH_MODEL_REGISTRY.json`, `TRINETRA_RISK_INTELLIGENCE_COMPARISON.csv`, `TRINETRA_EVENT_LEVEL_FORECASTING_METRICS.csv`, `TRINETRA_MULTI_MODEL_FUSION_EVALUATION.json`, and `D:\TRINETRA\phase6_4_cache\offline_sim_results.json`):

| Family | Model ID | Dim & Domain | Training / Validation Provenance | Key Measured Benchmark Metrics | Explicit Limitations Disclosed in UI |
|---|---|---|---|---|---|
| **Production** | `prod_world_model` | `280-D` / `production` | Synthetic/initial baseline (`best_model.pt`) | Operational MAE `0.293729`; `23.97ms` pipeline latency | Serves solely as frozen production reference; no wall-clock hazard outputs. |
| **Candidate C** | `cand_c_temporal_residual` | `280-D` / `cic17` | Phase 2.3/4.1 Protocol A (`candidate_model.pt`) | Forecasting Z-MAE `0.235423` vs `0.293729` prod | Failed detection precision/ROC-AUC gates; **UNPROMOTED**. |
| **Candidate D** | `D1..D4` | `280-D` (`cic17`/`cse18`/`joint`) & `65-D` (`ctu13`) | Phase 6.2 Full Corpus (`39,040,445` raw flows inventory) | `D1`: +16.80% known / +23.38% unseen MAE vs persistence | `D1` lacks wall-clock timestamps; `D4` exposed to CTU-13 Scenario 8 (`Murlo`). |
| **Candidate E** | `E1_cic17_fusion` | `280-D` / `cic17` | Phase 6.3 CIC-17 Protocol A (stopped Ep 12) | Known current AUC `0.7990`; Unseen `0.8508` | `val_hazard == 0.0` (zero onset gradients); zero-shot CSE-18 hazard is proxy only (`ECE=0.852`). |
| **Candidate E** | `E2_domain_aware_joint_ep1` & `_completed` | `280-D` / `joint_domain_a` | Ep-1 preserved baseline vs Ep-3/Ep-8 completed | Ep-1 `cse18_unseen` H300 ROC-AUC `0.6973` (ECE `0.0101`); Ep-1 beats completed on `cse18_val_es` (`0.6618` vs `0.4044`) | Joint `val_loss` dominated by CIC-17 `val_huber` (93.7% samples); `< 0.75` promotion bar. |
| **Candidate E** | `E3_wbce_cse18`, `E3_focal_cse18`, `E3_wbce_ctu13`, `E3_focal_ctu13` | `280-D` (`cse18`) & `65-D` (`ctu13`) | Phase 6.3 monotonic hazard heads; CTU-13 **excludes Scenario 8 (Murlo)** | `E3_wbce_ctu13` unseen `ctu13` H300 `0.6800`; standalone Murlo H300 `0.5292` | `cse18_known_test` H300 AUC `0.4120` under cross-day shift; requires Candidate F fusion & Platt calibration. |
| **Candidate F** | `F1_Weighted`, `F2_LogReg`, `F2_GBDT`, `F3_MoE` | `16-D` causal fusion vector | Fit **strictly on calibration partitions** (zero test leakage; causal historical residuals only) | `F2_GBDT` CIC-17 known AUC `0.8994` (PR-AUC `0.8487`, ECE `0.0166`); `F3_MoE` Murlo H300 `0.6375` (up from `0.5292`) | Murlo naive for E3/F but previously exposed to `D4`; cross-day CSE-18 known hazard AUC `0.3553` (`F3_MoE`) / `0.5760` (`F2_GBDT`) remains below `0.75`. |

---

## 2. Mandatory Provenance Disclosures Surfaced in Frontend & API

All 5 Phase 6.4/6.5 provenance disclosures are returned verbatim by `GET /api/v1/shadow/comparisons` and rendered prominently in `Phase64FusionResearchTab`:
1. `CIC-IDS2017` Protocol C `unseen_anc_dev` overlaps Protocol A `tr_anc` by `33,546` indices; `benign_neg_ctrl` overlaps `val_es + calib`.
2. `CIC-IDS2017` lacks synchronized wall-clock onset timestamps; multi-horizon pre-onset probabilities are hard-disabled (`None` / `N/A`, `UNSUPPORTED_NO_WALLCLOCK_TIMESTAMPS`).
3. `CTU-13` Scenario 8 (`Murlo`) was exposed during Phase 6.2 `D4` training, and strictly held out during `E3`, `HistGBDT_CTU13`, and Candidate F calibration fitting.
4. Candidate `E1` zero-shot `CSE-18` hazard scores act strictly as anomaly-coupled proxy scores (`val_hazard == 0.0` during `E1` training).
5. `ROC-AUC` reflects rank ordering rather than deployment classification accuracy; `39,040,445` raw flows represent total audited corpus inventory rather than independent IID samples.

---

## 3. Probability vs Anomaly vs Abstention Enforcement

- `AdvancedRiskIntelligenceEngine` separates `current_attack_prob` (attack presence now), `future_attack_prob` / `hazard_30s..300s` (wall-clock pre-onset probability), `network_anomaly_score` (`forecast_score` L1 excursion magnitude, explicitly labeled non-probabilistic), `operational_risk`, and `evidence_reliability`.
- When wall-clock timestamps are absent (`cic17`, `pcap_280d`, or `observation_ts=None`), `model_disagreement` computes std strictly over **valid enabled experts** to prevent over-abstaining due to missing hazard heads.
- `Causal ACI` (`TRINETRA_MULTI_MODEL_FUSION_EVALUATION.json`) resets interval adaptation cleanly at session boundaries.
