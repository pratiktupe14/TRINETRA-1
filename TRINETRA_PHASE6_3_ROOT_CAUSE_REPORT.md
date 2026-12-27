# TRINETRA — Phase 6.3 Scientific Root-Cause Investigation Report

**Date:** 2026-12-16  
**Workspace:** `D:\TRINETRA\TRINETRA-main`  
**Audit Scope:** Empirical & source-level root-cause investigation of Phase 6.2 `D1–D4` checkpoints, `D:\TRINETRA\phase6_2_materialized`, [candidate_d.py](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/candidate_d.py), [candidate_d_trainer.py](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/candidate_d_trainer.py), [sequence_partitions.py](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/forecasting_research/sequence_partitions.py), and [event_registry.py](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/forecasting_research/event_registry.py).

---

## 1. Reproducibility & Causal Integrity Verification

Before diagnosing modeling failures, Phase 6.2 evaluation data and target alignment were re-verified:

1. **Evaluation Reproducibility Confirmed:** Re-running `D2_CSE18_KnownTest` (`N=1,810`) and `D4_CTU13_KnownTest` (`N=1,241`) / `UnseenTest` (`N=167`) in `D:\TRINETRA\.venv_cuda` reproduced Phase 6.2 metrics identically (`D2 ktest drift ROC-AUC = 0.6396`, `hazard ROC-AUC = 0.5035`; `D4 ktest drift ROC-AUC = 0.5069`, `hazard ROC-AUC = 0.3934`; `D4 utest hazard ROC-AUC = 0.3000`).
2. **Timestamp Monotonicity & Causal Eligibility Verified:**
   - `CSE-CIC-IDS2018` (`10` sessions, `10,569` 30s bins): `non_monotonic_sessions = 0`, `eligible_while_attack_active = 0`, `y_pos_outside_elig = 0`.
   - `CTU-13` (`13` scenarios, `15,802` 30s bins): `non_monotonic_sessions = 0`, `eligible_while_attack_active = 0`, `y_pos_outside_elig = 0`.

---

## 2. Root Cause Findings (Verified Empirically)

### RC-1 — Why D1 Forecasts States Well (`+16.80% / +23.38%`) Yet Fails Attack Discrimination (`ROC-AUC 0.3746`)

- **Reversed Score Orientation Under Volumetric Attacks:** In `_eval_split`, post-onset detection scored samples by `score_drift = ||mu_{t+1|t} - S_t||_1` (the predicted step change magnitude). Measured directly across `D1_CIC17` splits:
  - `Train (sampled 12,000)`: Benign mean drift = `0.3798` vs Attack mean drift = `0.2285` (`drift ROC-AUC = 0.2067`).
  - `Val`: Benign = `0.3479` vs Attack = `0.2460` (`drift ROC-AUC = 0.3110`).
  - `ProtoA Test`: Benign = `0.3661` vs Attack = `0.2913` (`drift ROC-AUC = 0.3722–0.3746`).
- **Physical Cause:** Sustained `DoS`/`DDoS`/`PortScan` plateaus in `CIC-IDS2017` exhibit **lower window-to-window state variation** than heterogeneous benign web traffic, so both predicted step drift (`||mu - S_t||_1`) and realized prediction residual (`||mu - y_1||_1`, `AUC = 0.2519–0.3708`) are **smaller** during attacks than during benign periods.
- **Session Attack Skew in `70/15/15` Chronological Splits:** Because `CIC-IDS2017` session CSVs group attacks chronologically, `70/15/15` splits put `WebAttacks` (`19.9%` train vs `0.0%` val/test) and `DDoS` (`64.3% / 70.8%` vs `8.7%` test) disproportionately in train/val while test became dominated by `Wednesday DoS` (`65.7%`). State norm `||S_t||_2` `ROC-AUC` consequently flipped from `0.7599` (Train) -> `0.5483` (Val) -> `0.3994` (Test).

### RC-2 — Why D2 and D3 Underperform Persistence on `CSE-CIC-IDS2018` (`-17.34%` / `-30.96%`)

- **Severe Sample Scarcity & Cross-Day Covariate Shift in D2:** `CSE-CIC-IDS2018` compressed `16.23M` flows into `10,569` 30s bins across `10` days, leaving only **`2,835` training bins** (`14-02`, `15-02`, `16-02`) containing just **`~9` distinct attack events** (`87` pre-onset positive bins). Train-only normalization fitted on 3 days under-scaled heavy-tailed `DDoS`/`Infilteration` bursts on `21-02`, `23-02`, and `28-02..02-03` (`endpoints` `k=1` group MAE `0.4589` on KnownTest vs `0.000109` on CIC-17).
- **Negative Transfer in D3 (`Joint Domain A`):** In `D3`, `CIC-17` (`198,036` 10-flow windows, `delta_t=0.0`, `endpoints` `99%` masked to zero) overwhelmed shared normalization and the single shared `delta_mu_head`, corrupting `CSE-18` `30s`-bin forecasting (`-30.96%` KnownTest, `-10.05%` UnseenTest).

### RC-3 — Why D3 Hazard Prediction (`0.6577` / `0.6472`) Outperformed Raw Drift — and Overfitted Training

- **Why Hazard > Drift:** Supervised pre-onset hazard logits (`P(onset <= 300s)`) learn directional early indicators rather than unsigned `L1` step magnitude. On `D2` (`Train->Val`), even a simple causal `LogisticRegression` on `[S_t, rel_S, diffs, std]` outperformed D2's drift score (`Val ROC-AUC 0.6606` vs `0.4797`).
- **600x Sampling Memorization in D3:** Using 50/50 `WeightedRandomSampler` over `200,871` training steps forced `D3` to replay `CSE-18`'s `87` pre-onset positive bins roughly `35x/epoch` (`~600x` across 17 epochs), driving `tr18` hazard AUC to **`1.0000`** (`p_mean(0/1) = 0.0000 / 0.9996`) while dropping on unseen days (`Val 0.5949`, `KnownTest 0.6577`, `UnseenTest 0.6472`, `p_mean(0/1) = 0.0000 / 0.0000`).

### RC-4 — Why D4 (`CTU-13 Domain B`) Hazard Discrimination Fell Below Chance (`0.3934` / `0.3000`)

- **Scenario 3 Imbalance (94.6% Dominance):** `CTU13_scenario_3` (`8,019` bins) accounted for **`6,215 / 6,543` (`94.96%`)** of all `D4` training hazard-eligible bins and **`589 / 656` (`89.79%`)** of training pre-onset positives, drowning out Scenarios `1, 2, 6, 8`.
- **Cross-Scenario Baseline Shift (`Reversed Orientation`):** Because `D4` normalized globally on Scenarios `1, 2, 3, 6, 8` and fed absolute `65-D` states directly to `hazard_head`, scenario-level background rate shifts caused benign traffic in `KnownTest` (`5, 9, 10, 11`) to score *higher* mean predicted hazard than pre-onset windows: `p_mean(0/1) = (0.3925 / 0.3061)` (`ROC-AUC = 0.3934`).
- **Tiny Pre-Onset Test Support in Scenarios 7 & 12 (`utest`):** Scenarios `7` (`Sogou`) and `12` (`NSIS.ay`) totaled only `43` and `148` bins (`67.1%` active botnet), yielding just **`25` eligible pre-onset anchors (`20` positives, `5` negatives)** — insufficient sample size for reliable AUC/ECE (`0.3000`, `ECE 0.7044`). Meanwhile `val` (`Scen 4 + 13`) was `86.0%` active attack (`Scen 13` had `6/6` `100%` hazard positives!).
- **Simpler Supervised Probe Confirms Signal Exists:** On `D4 Train->Val`, L2 `LogisticRegression` achieved `ROC-AUC = 0.7561` (`PR-AUC = 0.6818`), confirming overfitting + scenario shift in `D4`'s MLP hazard head rather than absence of signal.

### RC-5 — Why 90% Gaussian Prediction Interval Coverage Was Only `40.4%–80.7%`

1. **Loss Weight Mismatch:** In `candidate_d_trainer.py`, `nll_loss_weight = 0.01` vs Huber loss weight `1.0` exerted negligible pressure to widen `log_sigma` on extreme residuals.
2. **Non-Gaussian Heavy-Tailed Traffic Errors:** Normalized traffic state residuals are heavy-tailed (`symlog` spikes on burst arrivals / port scans / domain shift), violating the Gaussian `+/- 1.64485 * sigma` quantile assumption. Distribution-free **split conformal calibration** (and online **Adaptive Conformal Inference** under shift) fit on an independent calibration split is required to approach nominal `90%` coverage.

---

## 3. Corrective Design Requirements for Phase 6.3 (`Candidate E`)

1. **Freeze Phase 6.2 Benchmarks & Create Disjoint Validation / Calibration / Untouched Splits** (avoid tuning on Phase 6.2 `test`/`known_test`/`unseen_test`; withhold `CTU-13 Scenario 8 Murlo` untouched).
2. **Strictly Causal Within-Context Relative Features + Trajectory Fusion (`E1` & `E3`)**: Separate predicted future dynamics (`mu - S_t, sigma`) from realized residuals (zero leakage!), add causal local normalization `(S_t - mean_{t-7:t-1}) / (std + eps)`, slopes, and multi-horizon `H=(30, 60, 120, 300)s` cumulative hazard heads.
3. **Domain-Separated Adapters & Heads (`E2`)**: Separate `CIC-17` vs `CSE-18` input normalization & output residual heads to prevent `-30.96%` negative transfer while sharing causal TCN representations.
4. **Scenario-Balanced & Focal/Weighted Event Training (`E3`)**: Balance gradient contributions across sessions/scenarios, regularize heavily (`dropout + weight_decay`), evaluate LogisticRegression & HistGradientBoosting baselines + benign/shuffled negative controls, and calibrate both probabilities and conformal uncertainty intervals strictly on held-out `calib` splits.
