# TRINETRA — Phase 6.4 Quantitative Target Evaluation & Scientific Limitations

**Sources:** `TRINETRA_MULTI_MODEL_FUSION_EVALUATION.json`, `TRINETRA_RISK_INTELLIGENCE_COMPARISON.csv`, `TRINETRA_EVENT_LEVEL_FORECASTING_METRICS.csv`, `D:\TRINETRA\phase6_4_cache\audit_results.json`.

---

## 1. Benchmark Evaluation Against Phase 6.4 Quantitative Targets

Targets are evaluated strictly and honestly without lowering thresholds or extrapolating beyond measured outputs:

| Target Criterion | Target Goal | Measured Result | Verdict |
|---|---|---|---|
| **Current Attack Discrimination (`CIC-IDS2017` known)** | `ROC-AUC >= 0.75` | **`F2_GBDT` ROC-AUC = `0.8994`** `[0.8938, 0.9052]`, **PR-AUC = `0.8487`** | **MET** |
| **Current Attack Discrimination (`CSE-CIC-IDS2018` / `CTU-13`)** | `ROC-AUC >= 0.75` | `F1_Weighted` CSE-18 known = `0.5835`; `E2_ep1` CSE-18 unseen = `0.6382`; `Stat_HistGBDT` CTU-13 known = `0.7017` (`F2_LogReg` = `0.6666`) | **NOT MET** |
| **Pre-Onset 300s Forecasting ROC-AUC (`CSE-18` / `CTU-13`)** | `ROC-AUC >= 0.75` | Best `E2_ep1` CSE-18 unseen = `0.6973` `[0.625, 0.776]`; Best `E2_comp` CSE-18 known = `0.6844`; Best `F3_MoE` CTU-13 unseen = `0.6900`; `F3_MoE` CTU-13 Murlo = **`0.6375`** | **NOT MET (`0.64–0.70` < `0.75`)** |
| **PR-AUC Over Single-Model Baseline** | Beat single models | **Met on `cic17_known` (`0.8487` vs `0.6786` E1 / `0.8176` HistGBDT) and `ctu13_murlo_holdout` hazard (`0.4525` F1 / `0.3844` F3 vs `0.2859` E3)**; mixed on `cse18_known` | **PARTIAL** |
| **Probability Calibration (`Brier` / `ECE` / `NLL`)** | Clear error reduction | **Met broadly:** e.g., `cse18_unseen` ECE `0.0370 -> 0.0069` (`Isotonic`) / `0.0080` (`Temp`); `ctu13_known` ECE `0.2163 -> 0.1060` (`Platt`); `cic17_known` ECE `0.0976 -> 0.0166` (`F2_GBDT`) | **MET (except base-rate shift on `ctu13_unseen`)** |
| **Event Recall & Low False Alarms (`FA/hr`)** | High event recall, low FA/hr | At 1% calib FPR on `cse18_unseen`, `F3_MoE` got **1.000 `Elev/High` recall at `0.15 FA/hr`**; on `cse18_known` @ 5% FPR got `1.000 Elev/High` recall at `8.01 FA/hr` | **PARTIAL** |
| **Nominal ~90% Conformal Coverage w/ Session Resets** | `~90%` zero leak | `evaluate_causal_aci_with_resets` (`k=1` & `k=5` delayed) got **`0.9391`** coverage with strict session resets | **MET (verified on shifted test benchmark)** |
| **CPU Inference Latency** | Low real-time latency | **`F3_MoE` + `RiskIntelligenceEngine` CPU p50 = `0.3444 ms`, p99 = `0.8101 ms`** per window | **MET** |
| **Abstention Under Stress (Missingness & Conflict)** | Safe abstention | Clean `0.0072` -> `55%` missingness **`1.0000`**, expert conflict **`0.9994`** | **MET** |

---

## 2. Preserved Scientific & Engineering Limitations

1. **`Candidate F` Target Performance Ceiling on Cross-Day Generalization (`CSE-18` & `CTU-13`):** Fusion cannot manufacture predictive signal beyond its upstream experts. Because `Candidate F` on `CSE-18` used `E3_wbce_cse18` (`0.4120` on `known_test`) as primary hazard expert rather than `E2` (`0.6844`), `F1`/`F3` inherited weak `CSE-18` known-test hazard ranking (`0.349`/`0.355`) while `F2_GBDT` partially recovered (`0.5760`). Feeding `E2` (`ep1` & `comp`) + multi-day OOF features will help, yet true pre-onset ROC-AUC remains in the **`0.64–0.70`** band across all architectures.
2. **`d1_cic17` Protocol C vs Protocol A Overlap & Absent Timestamps:** As uncovered in Task 2, `cic17_unseen_test` (`unseen_anc_dev`) overlaps `tr_anc` (`33,546` rows) and `benign_neg_ctrl` overlaps `val_es + calib`, and CIC-IDS2017 lacks synchronized wall-clock onset labels (`elig_hazard_multi == 0`). Only `cic17_known_test` is disjoint within Protocol A, and zero wall-clock forecasting claims can be made on CIC-IDS2017.
3. **`CTU-13 Scenario 8 (Murlo)` Historical Lineage:** `D4_ctu13_domain_b` (used for Domain B forecast anomaly score) saw Scenario 8 during Phase 6.2 training; only `E3`, `HistGBDT_CTU13`, and `Candidate F` training excluded Scenario 8.
4. **Abstention Tuning on Partially Invalid Inputs:** Computing disagreement over unmasked invalid hazard heads (`CIC-17` `hazard_head_valid=0`) caused `47%–69%` abstention on CIC-17; expert disagreement must condition exclusively on valid enabled heads (`active_experts`).
5. **No Promotion Authorized:** Candidates C, D, E (`E1`, `E2_ep1`, `E2_completed`, `E3`), and F (`F1`, `F2`, `F3`) ALL remain **strictly `RESEARCH_ONLY_UNPROMOTED`**, `SAFE_MODE=True`, and completely disconnected from live CyberHeal execution.
