# TRINETRA — Scientific Limitations, Root Causes & Research Roadmap (Phase 5.3)

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System  
**Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Phase:** 5.3 — Final Corrections & Offline Demonstration Readiness  

> [!IMPORTANT]
> **Engineering Defects vs. Scientific Model Constraints**
> All Phase 5.2 software/API/UI defects (`F-04`, `F-07`, `F-10`, `F-14`, `F-16`) have been resolved and verified in Phase 5.3. In contrast, the forecasting ceilings summarized below are **empirical scientific properties** of the frozen World Model checkpoints and passive NetFlow benchmarks. Per Phase 5.3 governance, **no `.pt` or `.joblib` checkpoints were modified or retrained**, **Candidate C remains `UNPROMOTED`**, and **`SAFE_MODE=True` remains enforced**.

---

## 1. Frozen Checkpoints & Observed Preprocessing Divergence

1. **Primary Production Checkpoint (`artifacts/world_model/best_model.pt` + `state_scaler.joblib`):**
   - Trained on unscaled synthetic state vectors (`mean ~ 0`, `std ~ 1`).
   - During live API inference via `PredictiveService` (`src/shield_rca/world_model/service.py`), raw physical CIC-IDS2017 / CSE-CIC-IDS2018 280-D states are passed without matched empirical standardization (`bytes ~ 1e6`, flow counters spanning orders of magnitude).
   - Comparing production `state_scaler.joblib` (`sha256: 05c489b7...`) against Candidate C `state_scaler.joblib` (`sha256: 91c97144...`) previously documented a `max_mean_diff` of **`118,100,000.0`** (`1.181e8`).
   - **Observed effect in Demo A & Demo B:** With `risk_sensitivity=1.5`, production `best_model.pt` produces low compressed raw risk scores on raw CIC-IDS2017 slices (`0.0543–0.1296`, `NO_TRIGGER`), reproduced in Phase 5.3 isolated runs (`0.0683` on CIC-IDS2017 Monday benign CSV; `0.0728` on CSE-CIC-IDS2018 Friday-23-02 sample). Thus `best_model.pt` functions responsibly as a non-triggering frozen baseline unless paired with explicit calibration or multi-signal gating.

2. **Isolated Candidate C Shadow Checkpoint (`phase2_3_temporal_residual_corrected`):**
   - Trained with empirical z-score standardization on matched `W=20` temporal residual windows from CIC-IDS2017.
   - Strong **z-normalized short-horizon residual fidelity** inside domain (`Protocol_A k=1` Z-MAE `0.201683`, `+18.82%` over Persistence `0.248434`; `Protocol_C k=1` Z-MAE `0.240222`, `+22.56%`; zero-shot `CIC-2017 -> CSE-2018 Win20` `0.653176`, `+8.82%`).
   - **Why Candidate C remains `UNPROMOTED (DO NOT PROMOTE)`:**
     - Fails promotion gate on `Botnet`: **`ROC-AUC = 0.5604 < 0.70`**.
     - Degrades under binning/cadence shift on **`CSE-CIC-IDS2018_30sBins`**: `Z-MAE = 4.464247` vs Persistence `4.332467` (**`-3.04%`**).

---

## 2. Sensitivity, False Warnings & Pre-Onset Generalization Limits

Observed across Phase 4.3 causal benchmark tables (`artifacts/final_project_completion/phase4_3/`), confirmed via `/api/v1/research/predictive-validation`:

| Regime / Dataset | Model / Channel | Empirical Result | Scientific Interpretation |
| :--- | :--- | :--- | :--- |
| **CIC-IDS2017 `Protocol_A_Test` (`k=1_win`)** | `F_CandC_WM_ExAnte_Drift` vs `H_MultiSignal_WithForecast` vs `G_MultiSignal_NoForecast` | Pre-onset `ROC-AUC`: `0.471211` (ExAnte) vs `0.607208` (H) vs `0.565023` (G); `39` pre-onset events in `16,398` eligible windows (`0.238%` positive prevalence) | Pure single-model ex-ante World Model drift on `W=20` windows is near chance; combining telemetry + forecast features yields modest separation (`0.6072`) but low precision (`0.003086`) due to extreme class imbalance. |
| **CSE-CIC-IDS2018 `Known_Test_Days` (`H=300s`)** | `F_CandC_WM_ExAnte_Drift` | Warned **`3 / 7` (`42.86%`)** pre-onset; median lead time **`120.0s`** (`HOIC = 90.0s`, `Brute Force -XSS = 120.0s`, `DDOS attack-LOIC-UDP = 150.0s`) at **`46.8 FW/1k`** (`5.9 FW/hr`) false warning rate | Useful advance signal exists on volumetric/bursty known families (`H=300s`), but alerting at raw drift thresholds alone produces excessive operational false warnings per hour. |
| **CSE-CIC-IDS2018 `Unseen_Holdout_Days` (`H=300s`)** | `F_CandC_WM_ExAnte_Drift` | **`0 / 5`** unseen events warned pre-onset; **`ROC-AUC = 0.556715`** (`Demo F`) | Unseen attack families (`Bot`, `Infiltration`) do not exhibit strong shared passive flow precursors prior to onset under frozen CIC-2017 representations. |
| **CTU-13 Native 65-D (`H=300s`)** | `G_MultiSignal` | **`11 / 21`** Known scenarios warned (`Neris = 180.0s`, `Rbot = 150.0s`, `Virut = 0 / 1`); **`0 / 3`** Unseen (`NSIS.ay`, `Sogou`) | Domain shift between enterprise botnet C2 flows (CTU-13) and synthetic lab traffic limits zero-shot generalization. |
| **Statistical & Conformal Validation** | Permutation & Shift Calibration | `100x` permutation control `ROC-AUC = 0.4976–0.5019` (`p <= 0.0297`); split-conformal coverage drops **`90.5% -> 73.3%–82.6%`** on CSE-2018 shift | Observed signals on known splits are statistically non-random, but cross-dataset covariate shift breaks fixed conformal calibration guarantees. |

---

## 3. Architectural Boundary: Passive Flow Telemetry vs. Host Internals

- Passive NetFlow / PCAP traffic does not inspect kernel syscalls, memory corruption, or local privilege escalation (`Execution`, `Persistence`, `Privilege Escalation`).
- Accordingly, Phase 5.3 formalizes `normalize_attack_stage_name` in `src/shield_rca/world_model/trigger_gate.py`: network-observable aliases (`C2_COMMUNICATION` -> `INFILTRATION`, `RECON_OR_SCAN` -> `RECONNAISSANCE`, `IMPACT_OR_EXFIL` -> `IMPACT`) normalize to causal network stages, while host-internal stages such as `EXPLOITATION` explicitly normalize to `AttackStage.UNKNOWN` and **never auto-trigger** (`HUMAN_REVIEW` / `NO_TRIGGER`).

---

## 4. Non-Retraining Research & Engineering Roadmap

Future phases outside Phase 5.3 stabilization should target the following prioritized, testable improvements:

1. **P1 — Online / Adaptive Quantile & Conformal Calibration Under Shift:**
   - Replace static split-conformal thresholds (`90.5% -> 73.3%` under shift) with adaptive conformal inference (ACI) or EWMA domain-quantile tracking per subnet/sensor without relying on labeled target-domain attacks.
2. **P2 — Cadence-Invariant Multi-Scale Temporal Encoders:**
   - Address `CSE-CIC-IDS2018_30sBins` degradation (`-3.04%` vs persistence) by training future next-generation candidates (NOT frozen Phase 5.3 models) across mixed aggregation intervals (`5s`, `15s`, `30s`, flow-count windows `W=20`) with explicit $\Delta t$ conditioning.
3. **P3 — Entity-Longitudinal Baselines & Alert Budget Control (`FW/hr` Constraint):**
   - Incorporate per-host historical periodicity (`24h` / work-hour profiles) before thresholding ex-ante drift, targeting false warning reduction from `5.9 FW/hr` down to `<= 0.5 FW/hr` at matched lead time.
4. **P4 — Out-of-Distribution / Open-Set Botnet & Low-and-Slow Detection:**
   - Combine unsupervised density/reconstruction bounds with multi-signal graph/DNS/TLS metadata features to improve recall on stealthy families (`Bot`, `Infiltration`, `NSIS.ay`, `Sogou`, `Virut`).
5. **P5 — Optional Host EDR Telemetry Corroboration:**
   - Ingest optional endpoint process/auth telemetry alongside NetFlow so host-internal `EXPLOITATION` / `PRIVILEGE_ESCALATION` stages receive direct multi-modal evidence rather than remaining `UNKNOWN` in passive-only capture.
