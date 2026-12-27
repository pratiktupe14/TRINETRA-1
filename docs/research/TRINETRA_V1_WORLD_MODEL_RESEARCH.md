# TRINETRA v1.0 — World Model & Predictive Forecasting Research Report

**Model Registry State:** **26** registered entries ([TRINETRA_RESEARCH_MODEL_REGISTRY.json](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_RESEARCH_MODEL_REGISTRY.json)) | **26/26** artifacts verified on disk | **0** experimental models promoted  
**Benchmark Source:** [TRINETRA_ADVANCED_WORLD_MODEL_COMPARISON.csv](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_ADVANCED_WORLD_MODEL_COMPARISON.csv), [TRINETRA_CANDIDATE_G_MODEL_CARDS.md](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_CANDIDATE_G_MODEL_CARDS.md), [TRINETRA_PRE_ONSET_FORECASTING_EVALUATION.json](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_PRE_ONSET_FORECASTING_EVALUATION.json)

---

## 1. Evolution & Scientific Methodology

TRINETRA investigates whether continuous latent network-state forecasting ($\hat{S}_{t+k|t}$) and multi-horizon hazard estimation can provide reliable early-warning security intelligence before or during network attacks:
1. **Production Baseline (`StateResidualDynamicsModel`, `143,816` params):** Residual MLP forecasting `280-D` traffic dynamics (`k = 1, 3, 5`). Frozen bit-identical at `SHA-256: 78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4`.
2. **Candidate C (`TemporalContextResidualModel_T8_S280`, `195,912` params):** Reduced CIC-IDS2017 `k=1` Z-MAE from `0.293729` (Production) and `0.285287` (Persistence) to **`0.235423`** (`+17.48%` over Persistence), **but remained UNPROMOTED** because reconstruction error did not reliably separate attack classes (`Protocol C` detection gates failed).
3. **Candidate D (`D1`–`D4`, `MultiScaleGroupGatedTCN`):** Added domain separation (`280-D Domain A` vs. `65-D Domain B`), symlog normalization, and `280-D` missingness masks (`D1` `k=1` MAE `+16.8%` vs Persistence; `D3` `300s` pre-onset ROC-AUC `0.6577`).
4. **Candidate E (`E1`–`E3`, Fusion & Hazard TCNs):** Added causal stepwise relative deviation, Focal/Weighted-BCE hazard losses, and Adaptive Conformal Prediction achieving `89.6%–90.8%` empirical coverage (`E2_ep1` `300s` ROC-AUC `0.6753`).
5. **Candidate F (`F1_FusionMLP`, `F2_LogReg`, `F2_GBDT`, `F3_MoE`):** Operated in a `16-D` calibrated statistical + World Model meta-space; `F2_GBDT` demonstrated strong known-split attack discrimination while preserving monotonic abstention rules.
6. **Candidate G (`G1`–`G3`, Domain-Aware Uncertainty & OOD Models):** Quantified `D3`-vs-`D2` preprocessing skew (`G1_CalibratedBaseline_E2_D2_Platt` improved `CSE-18 Unseen` ROC-AUC `0.5781 -> 0.6175`), added FiLM missingness/provenance modulation (`G2`), and unified monotonic cumulative hazard (`30s, 60s, 120s, 300s`), heteroscedastic uncertainty, and diagonal Mahalanobis OOD abstention (`G3`).

Visual Comparison: [02_candidate_g_discrimination_and_ece.png](file:///D:/TRINETRA/TRINETRA-main/artifacts/phase6_9_3_charts/02_candidate_g_discrimination_and_ece.png)

---

## 2. Quantitative Multi-Model Comparison Table

| Model Entry | Role / Status | Domain | Params | k=1 Z-MAE (Gain vs Pers.) | Curr ROC-AUC (ECE) | Pre-Onset 300s AUC (PR-AUC) | CPU / GPU P50 (ms) |
|---|---|---|---:|---:|---|---:|---:|
| `Persistence` | Reference Baseline | Domain A (`Std v1`) | 0 | `0.285287` (`0.0%`) | N/A | N/A | N/A |
| `prod_world_model` | **ACTIVE FROZEN** | Domain A (`Std v1`) | 143,816 | `0.293729` (`-2.96%`) | N/A (Risk Drift) | N/A | `0.76 ms` / N/A |
| `cand_c_temporal_residual` | UNPROMOTED Shadow | CIC-17 (`Std v1`) | 195,912 | `0.235423` (`+17.48%`) | Failed Promo Gate | N/A | `1.32 ms` / N/A |
| `D1_cicids2017` | UNPROMOTED | CIC-17 (`symlog v2`) | 297,233 | `0.358893` (`+16.80%`) | N/A | N/A (No wall clock) | `2.85 ms` / N/A |
| `D2_cse_cicids2018` | UNPROMOTED | CSE-18 (`symlog v2`) | 297,233 | `0.396004` (`-17.34%`) | N/A | `0.5035` (`0.0528`) | `7.75 ms` / N/A |
| `D3_joint_domain_a` | UNPROMOTED | Joint A (`symlog v2`) | 297,233 | `0.563997` (`-30.96%`) | N/A | `0.6577` (`0.0899`) | `2.51 ms` / N/A |
| `D4_ctu13_domain_b` | UNPROMOTED | CTU-13 (`65-D`) | 252,003 | `0.280691` (`+4.90%`) | N/A | `0.3934` (`0.2522`) | `3.04 ms` / N/A |
| `E1_cic17_fusion` | UNPROMOTED | CIC-17 (`symlog v2`) | 382,741 | `0.378570` (`+12.24%`) | N/A | `90% ACI cov: 0.900` | `35.03 ms` / N/A |
| `E2_domain_aware_joint_ep1` | UNPROMOTED | Joint A (`DomSep`) | 384,405 | `0.369939` (`-9.61%`) | N/A | `0.6753` (`0.1203`) | `13.16 ms` / N/A |
| `E3_Focal_CSE18` | UNPROMOTED | CSE-18 (`symlog v2`) | 333,830 | `0.394011` (`-16.75%`) | N/A | `0.6710` (`0.1074`) | `14.82 ms` / N/A |
| `G1_CalibratedBaseline_E2_D2_Platt` | UNPROMOTED Research | CSE-18 Unseen | 384,405 | `0.372651` (`-1.29%`) | `0.6175` (`ECE 0.2661`) | N/A | `13.10 ms` / N/A |
| `G2_cic17` | UNPROMOTED Research | CIC-17 Strict | 331,121 | `0.454465` (`-5.26%`) | `0.7549` (`ECE 0.0670`) | N/A | `5.30 ms` / `8.22 ms` |
| `G2_joint_domain_a` | UNPROMOTED Research | CSE-18 Known | 377,041 | `0.387942` (`-14.95%`) | `0.6463` (`ECE 0.0354`) | N/A | `10.26 ms` / `19.78 ms` |
| `G2_ctu13` | UNPROMOTED Research | CTU-13 (`65-D`) | 237,301 | `0.325139` (`-14.96%`) | **`0.6536`** (`ECE 0.0690`) | N/A | `5.16 ms` / `8.99 ms` |
| `G3_joint_domain_a` | UNPROMOTED Shadow | CSE-18 Known / Joint | 388,966 | `0.370587` (`-9.81%`) | **`0.7006`** (`ECE 0.0339`) | **`0.6664`** (`0.1245`) | `11.59 ms` / `24.06 ms` |
| `G3_cse18_transfer` | UNPROMOTED Research | CSE-18 Known | 388,966 | `0.362444` (`-7.39%`) | `0.6809` (`ECE 0.0340`) | `0.6660` (`0.1298`) | `11.88 ms` / `21.72 ms` |
| `G3_ctu13` | UNPROMOTED Research | CTU-13 (`65-D`) | 249,226 | `0.321594` (`-13.71%`) | `0.6296` (`ECE 0.0701`) | `0.4914` (`0.3312`) | `5.71 ms` / `11.09 ms` |

---

## 3. Pre-Onset Horizon & Generalization Reality Check

1. **`G3_joint_domain_a` Pre-Onset Hazard (CSE-18 Known Development Split, zero current-window attacks):**
   - `30s` Horizon (`n=1,417`, `7` positives): **ROC-AUC `0.7584`**, PR-AUC `0.0306`, ECE `0.0023`, Event Recall `14.29%` (`1/7`), False Alarms `6.21/hr`.
   - `300s` Horizon (`n=1,412`, `70` positives): **ROC-AUC `0.6664`**, PR-AUC `0.1245`, ECE `0.0087`, Event Recall `28.57%` (`2/7`, median lead `285.0s`), False Alarms `5.81/hr`.
2. **Unseen Cross-Day / Cross-Botnet Shift:**
   - On `CSE-18 Unseen` (`2.93x` base-rate shift vs Known), `G3_joint_domain_a` current-attack ROC-AUC drops to **`0.5648`** and `300s` hazard to `0.5622` (`0/5` warned).
   - On CTU-13 Botnet `Murlo Scenario 8`, `G2_ctu13` and `G3_ctu13` score **`0.5089`** and **`0.5048`** — establishing that unseen botnet C2 families cannot be reliably auto-blocked by any current neural checkpoint.
3. **Training-to-Inference Alignment & Abstention:** `ShadowIntelligenceService` enforces explicit `inference_preprocessor.py` artifact loading, domain/feature checks, and OOD diagonal Mahalanobis abstention (`AlertLevel.INSUFFICIENT_EVIDENCE` verified in Scenario S12 and Demo 2).
