# TRINETRA Phase 6.6.1 — Live World Model Domain Shift & Root-Cause Investigation

**Scope:** Read-only scientific investigation over `811` deduplicated canonical `280-D` live Wi-Fi states (`captured_states_all.npz`), `4,238` harvested live flows (`captured_flows_all.json`), `4,315` stored `shadow_predictions` rows (`shadow_rows_all.json`), and `D1_cicids2017/preprocessor_v2.json` from session `MON-6C84784925`.  
**Constraint Compliance:** No model weights, thresholds, scalers, or production code were altered.

---

## 1. The Investigated Phenomenon

- **Step 2 (5-min Wi-Fi):** Production `StateResidualDynamicsModel` risk `0.0744`; Shadow `E1_cic17_fusion+F3_MoE` mean prob `0.9474`, max `0.976` (`226/333` IPv6 flows).
- **Step 3 (30-min Wi-Fi):** Production risk mean `0.0890` (`latest = 0.1234`, `n=811` re-eval mean `0.0843`); Shadow `E1_cic17_fusion+F3_MoE` stored mean `0.9328` (`max = 0.9818`, `4,139` `High-risk warning`, `58` `Elevated risk`, `111` `Insufficient evidence`, `7` `Investigate`; `ood_detected = true` on `4,315/4,315` rows); IPv6 flows `3,923 / 7,495` (`52.34%`).

---

## 2. Controlled Experimental Proof: Unscaled vs `symlog + preprocessor_v2.json`

In `ShadowIntelligenceService.evaluate_sync`, raw `280-D` vectors from `TemporalWindowEngine` / `NetworkStateEncoder` (`L2 norm mean = 1.07e17`, `p50 = 8.70e16`) are passed directly into `E1_cic17_fusion` and `D1_cicids2017`, even though both checkpoints were trained on **symlog (`sign(x)*log1p(|x|)`) + `D1_cicids2017/preprocessor_v2.json` z-scores clipped to `[-12, 12]`**.

Re-evaluating the exact same `811` captured states with unmodified checkpoints side-by-side (`scripts/analyze_phase6_6_1_domain_shift.py`):

| Metric (`n = 811` Real Live States) | Current Live Path (Unscaled Raw 280-D) | Read-Only `symlog + preprocessor_v2.json` | Change / Interpretation |
|---|---:|---:|---|
| `E1_cic17_fusion` raw `curr_attack_logit` (mean / p50) | **`+4.2729`** / `+4.2614` | **`-6.5860`** / `-7.0866` | Unscaled magnitudes saturate logit positive |
| `E1_cic17_fusion` sigmoid prob (mean / p50 / p95) | **`0.9626`** / `0.9861` / `0.9990` | **`0.0229`** / `0.0008` / `0.0402` | **-97.6% drop** in mean current attack prob |
| `E1_cic17_fusion` uncertainty `sigma` (mean / p50) | `0.6465` / `0.6244` | `0.7130` / `0.7109` | Slightly broader predictive std in scaled space |
| `D1` forecast excursion MAE | `0.4435` (`p50=0.3667`) | `0.3760` (`p50=0.3686`) | Lower excursion on scaled inputs |
| `F3_MoE` fused threat prob (mean / p50 / p95 / max) | **`0.9578`** / `0.9675` / `0.9760` / `0.9807` | **`0.0956`** / `0.0726` / `0.1215` / `0.9650` | Aligns closely with calm traffic (**10x reduction**) |
| High-risk warnings (`prob >= 0.60`) | **`99.88%`** (`810 / 811`) | **`1.97%`** (`16 / 811`) | Drops false-warning rate by **97.91 percentage points** |
| Production `best_model.pt` Risk (Reference, non-prob) | `0.0843` (`p50=0.0738`, `max=0.1945`) | *N/A (uses LayerNorm MLP)* | Structurally bounded residual delta norm (`0–1` risk) |

![Domain Shift Raw vs Symlog Diagnostics](artifacts/phase6_6_1_charts/04_domain_shift_raw_vs_symlog_diagnostics.png)

---

## 3. Evaluation of All 10 Potential Causal Factors

| # | Candidate Factor | Verdict | Empirical Evidence from Live Capture & Diagnostics |
|---:|---|---|---|
| 1 | **Live network domain shift** | **CONFIRMED (Secondary)** | Even after exact `symlog + preprocessor_v2` scaling, `8.60%` of non-constant features exceed `|z| > 3.0`, driving the remaining `1.97%` (`16/811`, max `0.965`) high-score tail. |
| 2 | **IPv4 vs IPv6 feature distributions** | **CONFIRMED (Structural)** | IPv6 accounted for `52.34%` of flows (`55.79%` NAT64 `64:ff9b::`), `90.9%` TCP/`443` (`9.65 KB` mean), whereas IPv4 was `69.6%` UDP/`53` DNS (`0.45 KB` mean, `69.6%` zero TCP flags). |
| 3 | **Missing or incompatible features** | **CONFIRMED (Constant-Mask Mismatch)** | `28` features marked `constant_mask = True` (always `0` in `198,132` CIC-17 training rows: `bwd_psh_flags_*`, `bwd_avg_bulk_*`, `fwd_avg_bulk_*`, `*_pkt_len_skew_*`, `endpoint_*` dims `264..269`) are active in `27%–100%` of live Wi-Fi states. |
| 4 | **Incorrect preprocessing** | **PRIMARY CAUSE (Engineering Bug)** | `ShadowIntelligenceService.evaluate_sync` passes raw unscaled `NetworkStateEncoder` vectors directly into symlog/z-score-trained `E1`/`D1` weights without transforming them. |
| 5 | **Scaler distribution mismatch** | **CONFIRMED (Two-Fold)** | Production uses `artifacts/world_model/state_scaler.joblib` (`StandardScaler`), `D1`/`E1` used `preprocessor_v2.json` (`symlog + clip 12.0`), and live Wi-Fi exhibits `macro_rst_ratio |z|=14.92`, `rst_flag_cnt_mean |z|=13.87`, `ack_flag_cnt_max |z|=11.88`, `flow_bytes_per_s_mean |z|=4.98`. |
| 6 | **Training dataset bias** | **CONFIRMED** | CIC-IDS2017 was collected on legacy 2017 IPv4 lab servers (bulk counters zeroed, zero IPv6/NAT64, zero consumer DoH/QUIC bursts). |
| 7 | **Probability calibration limitations** | **CONFIRMED** | `F3_MoE` Platt calibration was fit on CIC-17/CSE-18/CTU-13 domain keys, not `live_280d`. Furthermore, `evaluate_sync` falls back to `stat_p = curr_prob`, artificially lowering disagreement (`0.0018`) when `curr_prob` saturates. |
| 8 | **Out-of-distribution inputs** | **CONFIRMED (100% Flagged)** | Unscaled `State Norm` (`10^7` in UI, `1.07e17` mean with sub-microsecond flows where `flow_bytes_per_s` hits `1.36e18`) triggered `ood_detected = true` in `4,315/4,315` stored rows; after scaling, `0.94%` of dims still exceed `|z| > 12`. |
| 9 | **Model uncertainty** | **PARTIALLY CONTRIBUTING** | `E1` uncertainty `log_sigma` stayed modest (`mean = 0.6465` unscaled, `0.7130` scaled) even at `10^17` input norm — demonstrating **overconfident uncertainty under extreme raw-scale OOD**, preventing uncertainty-based abstention except when fused inputs triggered `111/4,315` abstentions. |
| 10 | **Temporal windowing differences** | **CONTRIBUTING** | Live capture uses sliding `stride=1` over heterogeneous background/burst `T=20` flows (`flow_bytes_per_s` spikes on `0-us` micro-flows), creating `causal_hist_residual = 247k–320k` raw jumps when unscaled. |

---

## 4. Production Risk vs Experimental Probability Separation

Production `StateResidualDynamicsModel` risk (`0.0890` mean) measures **LayerNorm-stabilized multi-horizon state drift magnitude** (`||S_hat - S||`), NOT calibrated probability of malicious intent. Comparing it 1:1 with `E1_cic17_fusion+F3_MoE` attack probability (`0.9328` unscaled vs `0.0956` properly scaled) without separating anomaly residuals from supervised probabilities is scientifically invalid. Neither metric confirms malicious activity on this benign authorized Wi-Fi traffic.
