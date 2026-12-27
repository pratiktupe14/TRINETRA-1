# TRINETRA Phase 6.6.1 — Live Shadow Calibration & Reliability Audit

**Dataset:** `4,315` stored `live_280d` predictions in isolated `shadow_30m.db` (`MON-6C84784925`) + `811` offline side-by-side diagnostic states (`domain_shift_diagnostics.json`).  
**Routed Model:** `E1_cic17_fusion+F3_MoE` (`schema = v2_280d_symlog`), strictly unpromoted and isolated.

---

## 1. Stored Live Shadow Telemetry Summary (`n = 4,315`)

- **Current Threat Prob (`current_attack_prob`):** `mean = 0.9328`, `min = 0.0861`, `max = 0.9818`.
- **Alert Recommendations Emitted:**
  - `High-risk warning`: **`4,139`** (`95.92%`)
  - `Insufficient evidence` (abstained): **`111`** (`2.57%`)
  - `Elevated risk`: **`58`** (`1.34%`)
  - `Investigate`: **`7`** (`0.16%`)
- **OOD Flagging:** `ood_detected = true` on **`4,315 / 4,315` (`100.0%`)** of stored predictions (because raw `|x_np| > 12.0` on unscaled byte rates and ports).
- **Evidence Reliability:** `mean = 0.9588` (artificially elevated whenever unscaled `E1` `curr_prob ~ 0.996` was mirrored into `stat_p = curr_prob`, yielding near-zero `model_disagreement = 0.001834` in `seq=2`, whereas earlier warmup steps had `disagreement = 0.32631`).
- **Wall-Clock Pre-Onset Hazards (`30s`, `60s`, `120s`, `300s`):** **`4,315 / 4,315` strictly `None` / `N/A`** (`UNSUPPORTED_LIVE_DOMAIN_NO_WALLCLOCK_TRAINING`). Zero fabricated future attack probabilities.

---

## 2. Calibration Defect Audit

1. **Missing `preprocessor_v2.json` Transform in `ShadowIntelligenceService`:**
   - Although stored records declare `"scaler_version": "v2_280d_symlog"`, `evaluate_sync()` skips `symlog` and `(x - mean)/scale` before calling `E1` and `D1`.
   - Side-by-side verification proved `symlog + preprocessor_v2.json` lowers `E1` logit from `+4.2729` to `-6.5860`, lowers `F3_MoE` calibrated probability from `0.9578` to `0.0956` (`p50 = 0.0726`), and cuts `>= 0.60` false warnings from `99.88%` to `1.97%`.
2. **Self-Echoed Statistical Baseline in Live Mode:**
   - `stat_p = float(statistical_prob_override) if statistical_prob_override is not None else curr_prob` (`shadow_intelligence_service.py:495`) causes expert #0 (`DeepCurrentAttackProb`) and expert #2 (`StatisticalBaseline(HistGBDT)`) in `build_fusion_matrix` to become identical (`0.9961 == 0.9961` seen in `shadow_rows_all.json`), masking model disagreement and preventing appropriate `F3_MoE` abstention under `live_280d` domain shift.
3. **Micro-Duration Rate Outliers (`duration_us ~ 0`):**
   - `1-packet` / sub-microsecond flows yield `flow_bytes_per_s` up to `1.36e18`, inflating unscaled `causal_hist_residual` to `247,866–320,506` and forecast intervals to `~1.16e6`. `symlog` + `clip_z = 12.0` tames this completely.

---

## 3. Recommended Phase 6.7 / World Model Fixes (Deferred Pending Approval)

1. Apply `symlog` + target `preprocessor_v2.json` standardization inside `ShadowIntelligenceService.evaluate_sync` for all `v2_280d_symlog` models (`D1`–`D3`, `E1`–`E3`) before tensor inference.
2. Floor effective flow duration in `RealtimeFlowAggregator` (`max(duration_us, 1.0)` or minimum NIC wire serialization time) to prevent `10^18 B/s` spikes.
3. Either run a real tabular statistical baseline or set `stat_clf_prob` neutrally / mark live statistical expert missing (`missing_frac` aware) instead of copying `curr_prob`.
4. Suppress actionable UI `"High-risk warning"` strings in `live_280d` whenever `ood_detected=True` and domain calibration for consumer Wi-Fi IPv6/UDP traffic has not been validated.
