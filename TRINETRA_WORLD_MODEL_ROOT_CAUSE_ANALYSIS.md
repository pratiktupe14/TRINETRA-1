# TRINETRA — World Model Mathematical & Empirical Root Cause Analysis

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System  
**Scope:** Exact mathematical & empirical diagnosis of observed deficiencies across `best_model.pt` (`StateResidualDynamicsModel`) and `Candidate C` (`TemporalContextResidualModel`)  

---

## 1. Fundamental Distinction: Forecasting Error vs. Threat Classification Error

A critical finding across Phase 2.8–5.3 is that **low forecasting error does not automatically imply high threat classification precision**:
- **Forecasting Error** measures regression accuracy in state space: $\text{MAE} = \frac{1}{D}\sum_{i=1}^D |\hat{S}_{t+k,i} - S_{t+k,i}|$ and $\text{MSE} = \frac{1}{D}\|\hat{S}_{t+k} - S_{t+k}\|_2^2$. Because normal background traffic accounts for `80.3%`–`99.76%` of windows (`CIC-2017` `19.7%` flow attack ratio; `Thursday Infiltration` `0.24%` pair ratio), minimizing average state regression loss optimizes benign dynamics primarily.
- **Threat Classification / Pre-Onset Error** measures binary discrimination $P(\text{attack}_{t+k} = 1 \mid \mathcal{F}_{\le t})$ across ROC-AUC, PR-AUC, Precision, Recall, and False Warnings per `1,000` benign observations (`FW/1k`). An unsupervised forecasting residual $\|\hat{S}_{t+1} - S_t\|$ assumes *all large unpredicted jumps are malicious*—violated whenever benign bursts occur or stealthy botnets blend into benign volume variance.

---

## 2. Confirmed Root Causes & Mathematical / Empirical Proof (`RC-01` – `RC-09`)

### `RC-01` — LayerNorm Scale Erasure + Unscaled Raw Inference = Risk-Score Compression (`0.054–0.130`)
- **Measured Evidence:**
  - `artifacts/world_model/state_scaler.joblib` (`PROD_SCALER`) was fit on **`n_samples_seen_ = 360`** unit synthetic states (`mean` $\in [-0.352, +0.265]$, `scale` $\in [0.777, 1.188]$).
  - `Candidate C state_scaler.joblib` was fit on **`n_samples_seen_ = 164,543`** real CIC-IDS2017 states, where feature scales span **11 orders of magnitude** (`5.71e-4` to `1.184e8`, max mean `1.181e8` at dim `57` `flow_iat_total_max`; **`82 / 280` dims have `scale > 1e6`**).
  - Direct inference probe of frozen `best_model.pt` via `WorldModelInference` + `PredictiveRiskEstimator` yields:
    - Zero vector (`0`): `delta_mean = 0.013356`, `risk_score = 0.022066`.
    - Unit vector (`1.0`): `delta_mean = 0.020429`, `risk_score = 0.030856`.
    - Constant `1e6` vector: `delta_mean = 0.057555`, `risk_score = 0.089783`.
    - Candidate C CIC-2017 mean vector (`up to 1.181e8`): `delta_mean = 0.055215`, **`risk_score = 0.074118`**.
- **Mathematical Proof:** Inside `StateResidualDynamicsModel.forward` (`model.py:59-72`), `input_proj` computes $\text{LayerNorm}(W_1 S_t + W_c c + b_1)$. LayerNorm normalizes hidden variance per sample across `hidden_dim`, dividing out raw input magnitude $\|S_t\|_2 \sim 10^8$. Downstream `delta_head` outputs synthetic unit-scale deltas $|\Delta\hat{S}| \sim 0.055$. Then `PredictiveRiskEstimator` (`risk_estimator.py:216`) maps `weighted_drift` $\approx 0.051$ through $1 - \exp(-1.5 \times 0.051) \approx 0.074$ — permanently trapped far below Trigger Gate `risk_review_threshold = 0.35` (`SCEN-01..08`: `0.0543–0.1296`, `Demo B`: `0.0728`).

### `RC-02` — Low Threat Sensitivity on Stealthy Attacks (`Botnet`, `PortScan`, `WebAttack`, `Infiltration`)
- **Empirical Evidence (`TRINETRA_ATTACK_SCENARIO_RESULTS.json` & `DETECTION_METRICS.csv`):**
  - Low-volume or mimics-normal-session traffic leaves macro byte/packet rates near benign medians (`SCEN-07 WebAttack` `8,277 pkts/s` composite score `0.190` vs benign `SCEN-08` `767,276 pkts/s` composite `0.191`).
  - Both Production (`ROC-AUC = 0.5074`, divergence `1.0044x`) and Candidate C (`ROC-AUC = 0.5604`, `mean_benign_residual = 0.2614` vs `mean_attack_residual = 0.2796`, divergence `1.0696x`) fail to separate `Friday-Morning Botnet` (`1,796 / 19,098` pairs) from benign traffic.

### `RC-03` — High False-Warning Rates & Base-Rate Fallacy
- **Mathematical Cause:** By Bayes' theorem, when pre-onset positive prevalence $p \ll 1$ (`39 / 16,398 = 0.238%` in CIC-2017 `Proto A k=1`; `70 / 28,855 = 0.243%` in `Infiltration`; `7 / 1,416 = 0.494%` in `CSE-2018 H=300s`), false discovery rate obeys:
  $$\text{FDR} = \frac{\text{FPR}(1-p)}{\text{TPR}\cdot p + \text{FPR}(1-p)}$$
  Even at `0.97%` FPR (`279` FPs on `Thursday Infiltration`), precision collapses to `12 / 291 = 4.12%` (`95.9%` FDR). Similarly, raw ex-ante drift (`F_CandC_WM_ExAnte_Drift`) emits **`24.52–46.81 FW/1k`** (`2.91–5.90 FW/hr`) on `CSE-2018 Known_Test_Days` and `57.70 FW/1k` for unsupervised `H` on `Proto C`.

### `RC-04` — Limited Unseen Attack Forecasting (`0/5` CSE-2018, `0/3` CTU-13)
- **Empirical Evidence (`ATTACK_CATEGORY_EVALUATION.csv`):**
  - Known attack families share macro flood signatures with training (`HOIC 90s`, `Brute Force-XSS 120s`, `LOIC-UDP 150s` = `3/7` on CSE-2018; `Neris 180s`, `Rbot 150s` = `11/21` on CTU-13).
  - Held-out unseen attack families without shared training precursors drop to **`0 / 5` (`Bot 0/1`, `Infilteration 0/4`; `ROC-AUC = 0.556715`)** on CSE-2018 and **`0 / 3` (`NSIS.ay 0/1`, `Sogou 0/2`)** on CTU-13. Without density/OOD uncertainty modeling or multi-modal indicators, rigid thresholds fitted on validation cannot fire reliably.

### `RC-05` — Cross-Dataset Cadence Shift Degradation (`CSE-CIC-IDS2018_30sBins`)
- **Empirical Evidence (`WORLD_MODEL_FORECAST_BENCHMARK.csv`):**
  - On matching `W=20` flow windows (`CROSS_2017_TO_2018_WIN20`, frozen CIC-2017 scaler), Candidate C beats Persistence on pre-onset transitions (**`0.653176` vs `0.716395`, `+8.82%`** at `k=1`).
  - When aggregated into `30`-second time bins (`CSE-CIC-IDS2018_30sBins`), packet/byte variance changes drastically (`ACTIVE_POST_ONSET` Persistence Z-MAE jumps to **`22.62`**, Candidate C `22.73`), causing Candidate C to **degrade `-3.04%` (`k=1`), `-7.35%` (`k=3`), `-7.69%` (`k=5`)** on Known days and **`-14.16%` to `-24.64%`** on Unseen days, while split-conformal coverage drops **`90.5% -> 73.3%–82.6%`** (`FORECAST_UNCERTAINTY_REPORT.md`).

### `RC-06` — Sensitivity to Missing &Collector-Specific Features
- CIC-IDS2017 lacks `Timestamp`, `Src IP`, `Src Port`, `Protocol` (`feature_mapping_report.json`: `5` unavailable columns zero-filled/inferred, leaving `1,001,227` flows with `protocol = unknown`).
- Because the `280-D` input carries **no missing-value binary mask** and no provenance confidence indicator, zero-filled unavailable features (`src_port=0`, `*_pkt_len_skew=0`) are indistinguishable from genuine zero-valued network measurements.

### `RC-07` — Training vs. Inference Preprocessing Divergence
- Candidate C was trained with `StandardScaler` (`state_scaler.joblib`, `164,543` samples, post-F276 clamp `<= 100.0`). Meanwhile, active `PredictiveService` executes `best_model.pt` *without* `StandardScaler` because `artifacts/world_model/state_scaler.joblib` belongs to the 360-sample synthetic space (`n_samples_seen_=360`). Heavy-tailed raw features (bytes/sec, IATs up to `1.18e8`) remain un-compressed (`no log1p`), amplifying covariate outlier leverage.

### `RC-08` — Limited Temporal Context in MLP Backbones & Fixed `W=20` Horizon
- Both `StateResidualDynamicsModel` (`143,816` params) and `TemporalContextResidualModel` (`195,912` params) take only the single current summary snapshot $S_t \in \mathbb{R}^{280}$ (`model.py:96`: `current_state[:, -1, :]`!) rather than recurrent multi-step window trajectories $S_{t-T+1:t}$, discarding multi-minute pre-onset buildup trajectories (`> 60–300s`). Meanwhile `TimeHorizonConditioner` embeds integer $k \in [0, 15]$ calibrated solely to 10-flow step indices rather than physical multi-scale windows (`5s`, `15s`, `30s`, `300s`).
