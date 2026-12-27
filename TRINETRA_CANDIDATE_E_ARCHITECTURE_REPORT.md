# TRINETRA — Phase 6.3 Candidate E Architecture & Ablation Report

**Date:** 2026-12-17  
**Workspace:** `D:\TRINETRA\TRINETRA-main`  
**Implementation:** [candidate_e.py](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/candidate_e.py), [conformal_calibration.py](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/conformal_calibration.py), [test_phase6_3_candidate_e.py](file:///d:/TRINETRA/TRINETRA-main/tests/test_phase6_3_candidate_e.py)  
**Isolation Governance:** All checkpoints isolated under `artifacts/world_model/candidates/candidate_e/`; `SAFE_MODE=True`; zero modifications to production `best_model.pt`, Candidate C, Candidate D, or CyberHeal thresholds.

---

## 1. Architecture Variants (`E1`, `E2`, `E3`)

All Candidate E models remain well under the `500,000`-parameter edge budget and enforce **strict causality** (`CausalDilatedTCNBlock` left-only padding, no realized future forecast residuals anywhere in inference features, and monotonic cumulative hazard logits `l_0 <= l_1 <= l_2 <= l_3` guaranteeing `P(<=30s) <= P(<=60s) <= P(<=120s) <= P(<=300s)`):

1. **Candidate E1 — `ForecastHazardFusionTCN` (`382,741` params, Domain A `280-D`):**
   - Masked 5-group semantic encoder (`continuous 150`, `flags 48`, `shape 66`, `endpoints 6`, `macro 10`) + `d=(1, 2, 4)` causal TCN (`hidden_dim=96`).
   - Computes causal trajectory summaries (`vel = S_t - S_{t-1}`, `accel`, `rel_curr = (S_t - mean(S_{t-7:t-1})) / (std + 0.15)`) and fuses them with **predicted** `k=1` state deltas `delta_mu_{t+1|t}` and predicted uncertainty `log1p(sigma_{t+1|t})` into cumulative multi-horizon hazard logits and an auxiliary `curr_attack_logit` head (`0.15` training weight).
2. **Candidate E2 — `DomainAwarePredictiveWorldModel` (`384,405` params, Domain-Separated Joint A `280-D`):**
   - Uses domain-separated inputs (`CIC-17` scaled by `pre_d1` vs `CSE-18` scaled by `pre_d2`), per-domain learnable affine adapters (`dom_scale[d], dom_shift[d]`), FiLM provenance modulation (`collector_id, log_dt, obs_ratio, proto_cert`), shared causal TCN, and **completely separated output residual heads** (`delta_mu_cic17 / log_sig_cic17` vs `delta_mu_cse18 / log_sig_cse18`) preventing 10-flow CIC-17 dynamics from overwriting 30s-bin CSE-18 dynamics.
   - Balanced 75%/25% weighted sampling prevents the `600x` CSE-18 positive memorization observed in Phase 6.2 `D3`.
3. **Candidate E3 — `EventAwareHazardTCN` (`333,830` params `280-D`; `230,120` params `65-D`):**
   - Dual-branch causal encoder combining raw `[x_seq, mask_seq]` with strictly causal stepwise within-context relative deviations `compute_causal_stepwise_relative` (`(x_t - mean(x_{<t})) / (std(x_{<t}) + 0.20)`), invariant to static inter-day and inter-scenario volume offsets.
   - Causal attention pooling across the `T=8` context window + `rel_curr, vel, win_std` projection -> cumulative monotonic `H=(30, 60, 120, 300)s` hazard head. Evaluated under both **Weighted BCE (`E3_wbce_*`)** and **Focal Loss `alpha=0.75, gamma=2.0` (`E3_focal_*`)** ablations, with scenario-balanced weighting on `CTU-13` (withholding `Scenario 8 Murlo` completely untouched).

---

## 2. Training & Convergence Outcomes (`D:\TRINETRA\.venv_cuda`, RTX 3050 6GB)

| Experiment | Dataset & Schema | Loss Mode | Status | Epochs (`Best Ep`) | Best Val Loss | Best Checkpoint SHA-256 (prefix) |
|---|---|---|---|---:|---:|---|
| **`E1_cic17_fusion`** | CIC-IDS2017 (`280-D`) | `wbce` | `EARLY_STOPPED` | `12/20` (`7`) | `0.201970` | `e2e7dc93070b90b2...` |
| **`E2_domain_aware_joint`** | DomainSep Joint A (`280-D`) | `wbce` | `PAUSED_BY_RESOURCE_GUARD`* | `1/18` (`1`) | `0.267145` | `d8d24416f1cfcc54...` |
| **`E3_wbce_cse18`** | CSE-CIC-IDS2018 (`280-D 30sBins`) | `wbce` | `COMPLETED_REQUESTED_EPOCHS` | `25/25` (`21`) | `0.425235` | `df714960df57edea...` |
| **`E3_focal_cse18`** | CSE-CIC-IDS2018 (`280-D 30sBins`) | `focal` | `EARLY_STOPPED` | `9/25` (`3`) | `0.352469` | `e73280e292832b7f...` |
| **`E3_wbce_ctu13`** | CTU-13 (`65-D`, Murlo HeldOut) | `wbce` | `EARLY_STOPPED` | `7/25` (`1`) | `0.387989` | `efb69934fd940578...` |
| **`E3_focal_ctu13`** | CTU-13 (`65-D`, Murlo HeldOut) | `focal` | `EARLY_STOPPED` | `7/25` (`1`) | `0.378619` | `2fc20da43588b1ae...` |

*\*Note: `E2` paused cleanly after epoch 1 under the `1.25 GB` runtime RAM guard with user authorization to evaluate its epoch-1 checkpoint directly rather than closing active user applications.*

---

## 3. Ablation Findings ([TRINETRA_MODEL_ABLATION_STUDY.csv](file:///d:/TRINETRA/TRINETRA-main/TRINETRA_MODEL_ABLATION_STUDY.csv))

1. **Domain-Separated Heads & Adapters (`D3` vs `E2_ep1` on `CSE18_KnownTest_Dev`):**
   - `D3` shared head: `k=1` MAE = `0.563997` (`-30.96%` vs Persistence), `H=300s` ROC = `0.6577`, PR = `0.0899`.
   - `E2` domain-separated + FiLM (even after just 1 epoch): `k=1` MAE improved to **`0.369939`** (`-9.61%` vs Persistence, cutting error by **`21.35` percentage points** relative to `D3`), while reaching **`H=300s` ROC = `0.6753`, PR = `0.1203`**, and `H=60/120/300s` Unseen ROC = `0.7032 / 0.7003 / 0.6973`.
2. **Weighted BCE vs Focal Loss (`E3` on `CSE18_KnownTest_Dev` vs `CSE18_UnseenTest_Dev`):**
   - On `CSE18_KnownTest_Dev`, Focal Loss outperformed Weighted BCE (`H=300s` ROC **`0.6710` vs `0.4120`**, PR **`0.1074` vs `0.0457`**; `H=30s` ROC **`0.6878` vs `0.5222`**).
   - Conversely, on `CSE18_UnseenTest_Dev`, Weighted BCE held `H=300s` ROC **`0.6552`** (`2/5` events detected, `0.0 FA/hr`), whereas Focal dropped to `0.4465` — reflecting high sensitivity to training-day rare-event tuning when only `~9` training events exist.
3. **Current-Attack Discrimination (`E1` Auxiliary Head vs `D1` Drift):**
   - On `CIC-IDS2017`, adding `curr_attack_logit` (`0.15` weight) raised current-window attack ROC-AUC from **`0.3746` (`D1` drift)** to **`0.7971`** (`ProtoA_Test`) and **`0.8512`** (`ProtoC_Unseen`), with **`0.81%` (`0.0081`)** alert rate on `Monday-WorkingHours` pure-benign traffic — while retaining `+12.24%` (`ProtoA`) / `+16.38%` (`ProtoC`) forecasting gain over Persistence. (CPU `p50` latency increased from `2.85 ms` to `35.03 ms` in `E1` / `11.98–15.28 ms` in `E2/E3` due to larger trajectory projections; optimizing this remains future work.)
4. **Scenario-Balanced `E3` vs `HistGBDT` on `CTU-13`:**
   - Scenario balancing + heavy hazard weighting (`0.80`) improved `E3` pre-onset ROC-AUC over `D4` (`0.3934 -> 0.4662` KnownTest, `0.3000 -> 0.7700` tiny `n=25` UnseenTest), but degraded `k=1` state MAE (`-14.31% / -16.10%` vs `D4`'s `+4.90%`). On `CTU-13` `Fresh Murlo`, simpler **`HistGBDT_CausalRel` (`ROC=0.6442, PR=0.3689`)** outperformed both neural `E3` variants (`0.5292 / 0.5283`).
